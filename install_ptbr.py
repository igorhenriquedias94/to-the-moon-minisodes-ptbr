#!/usr/bin/env python3
"""
Instalador de tradução PT-BR (fã / não oficial) para:
  To the Moon: Sigmund Minisode 1 & Minisode 2

Compatível com PortMaster (ArkOS, JelOS, ROCKNIX, MuOS, AmberELEC, etc.)
e versões PC (Linux, macOS e Windows mkxp) que utilizam lang.dat + RGSSAD.

Não contém nenhum asset, imagem, áudio ou texto original em inglês do jogo.
Requer uma cópia legítima de To the Moon já instalada.
"""

import argparse
import copy
import hashlib
import io
import json
import os
import pathlib
import shutil
import struct
import sys
import zipfile
from dataclasses import dataclass, field


# ============================================================================
# Ruby Marshal 4.8 reader / writer (pure Python stdlib)
# ============================================================================

@dataclass
class RubySymbol:
    name: bytes

    def __repr__(self):
        return f":{self.name.decode('utf-8', 'replace')}"

    def __hash__(self):
        return hash(self.name)

    def __eq__(self, other):
        return isinstance(other, RubySymbol) and self.name == other.name


@dataclass
class RubyString:
    data: bytes
    ivars: list = field(default_factory=list)

    def text(self) -> str:
        return self.data.decode("utf-8", errors="replace")


@dataclass
class RubyObject:
    classname: RubySymbol
    ivars: list = field(default_factory=list)

    def get(self, key: str):
        kb = key.encode("ascii")
        for k, v in self.ivars:
            if k.name == kb:
                return v
        return None

    def set(self, key: str, val):
        kb = key.encode("ascii")
        for idx, (k, _v) in enumerate(self.ivars):
            if k.name == kb:
                self.ivars[idx] = (k, val)
                return
        self.ivars.append((RubySymbol(kb), val))


@dataclass
class RubyUserDef:
    classname: RubySymbol
    data: bytes


@dataclass
class RubyFloat:
    raw: bytes


@dataclass
class RubyBignum:
    sign: bytes
    data: bytes


class MarshalReader:
    def __init__(self, data: bytes):
        self.buf = io.BytesIO(data)
        self.symbols = []
        self.objects = []
        maj, minv = self.buf.read(2)
        if (maj, minv) != (4, 8):
            raise ValueError(f"Unsupported Ruby Marshal version {maj}.{minv}")

    def read_byte(self) -> int:
        b = self.buf.read(1)
        if not b:
            raise EOFError("Unexpected EOF in Marshal stream")
        return b[0]

    def read_int(self) -> int:
        c = self.read_byte()
        if c >= 128:
            c -= 256
        if c == 0:
            return 0
        if c > 0:
            if 4 < c < 128:
                return c - 5
            n = 0
            for i in range(c):
                n |= self.read_byte() << (8 * i)
            return n
        if -129 < c < -4:
            return c + 5
        c = -c
        n = -1
        for i in range(c):
            n &= ~(0xFF << (8 * i))
            n |= self.read_byte() << (8 * i)
        return n

    def read_symbol(self) -> RubySymbol:
        t = chr(self.read_byte())
        if t == ":":
            n = self.read_int()
            s = RubySymbol(self.buf.read(n))
            self.symbols.append(s)
            return s
        if t == ";":
            return self.symbols[self.read_int()]
        raise ValueError(f"Expected symbol tag, got {t!r}")

    def read(self):
        t = chr(self.read_byte())
        if t == "0":
            return None
        if t == "T":
            return True
        if t == "F":
            return False
        if t == "i":
            return self.read_int()
        if t == ":":
            n = self.read_int()
            s = RubySymbol(self.buf.read(n))
            self.symbols.append(s)
            return s
        if t == ";":
            return self.symbols[self.read_int()]
        if t == "@":
            return self.objects[self.read_int()]
        if t == '"':
            n = self.read_int()
            s = RubyString(self.buf.read(n))
            self.objects.append(s)
            return s
        if t == "I":
            obj = self.read()
            num_ivars = self.read_int()
            ivars = [(self.read_symbol(), self.read()) for _ in range(num_ivars)]
            if isinstance(obj, RubyString):
                obj.ivars = ivars
            elif isinstance(obj, RubyObject):
                obj.ivars.extend(ivars)
            return obj
        if t == "[":
            n = self.read_int()
            arr = []
            self.objects.append(arr)
            for _ in range(n):
                arr.append(self.read())
            return arr
        if t == "{":
            n = self.read_int()
            d = []
            self.objects.append(d)
            for _ in range(n):
                k = self.read()
                v = self.read()
                d.append((k, v))
            return ("HASH", d)
        if t == "o":
            cls = self.read_symbol()
            obj = RubyObject(cls)
            self.objects.append(obj)
            n = self.read_int()
            for _ in range(n):
                k = self.read_symbol()
                v = self.read()
                obj.ivars.append((k, v))
            return obj
        if t == "u":
            cls = self.read_symbol()
            n = self.read_int()
            u = RubyUserDef(cls, self.buf.read(n))
            self.objects.append(u)
            return u
        if t == "f":
            n = self.read_int()
            f = RubyFloat(self.buf.read(n))
            self.objects.append(f)
            return f
        if t == "l":
            sign = self.buf.read(1)
            n = self.read_int()
            b = RubyBignum(sign, self.buf.read(n * 2))
            self.objects.append(b)
            return b
        raise ValueError(f"Unsupported Marshal tag {t!r} at pos {self.buf.tell() - 1}")


class MarshalWriter:
    def __init__(self):
        self.buf = io.BytesIO()
        self.buf.write(b"\x04\x08")
        self.sym_map = {}

    def write_int(self, n: int):
        if n == 0:
            self.buf.write(b"\x00")
        elif 0 < n < 123:
            self.buf.write(bytes([n + 5]))
        elif -124 < n < 0:
            self.buf.write(bytes([(n - 5) & 0xFF]))
        elif n > 0:
            b = []
            v = n
            while v > 0:
                b.append(v & 0xFF)
                v >>= 8
            self.buf.write(bytes([len(b)]) + bytes(b))
        else:
            b = []
            v = n
            while v != -1:
                b.append(v & 0xFF)
                v >>= 8
            self.buf.write(bytes([(-len(b)) & 0xFF]) + bytes(b))

    def write_symbol(self, sym: RubySymbol):
        if sym.name in self.sym_map:
            self.buf.write(b";")
            self.write_int(self.sym_map[sym.name])
        else:
            idx = len(self.sym_map)
            self.sym_map[sym.name] = idx
            self.buf.write(b":")
            self.write_int(len(sym.name))
            self.buf.write(sym.name)

    def write(self, obj):
        if obj is None:
            self.buf.write(b"0")
        elif obj is True:
            self.buf.write(b"T")
        elif obj is False:
            self.buf.write(b"F")
        elif isinstance(obj, int):
            self.buf.write(b"i")
            self.write_int(obj)
        elif isinstance(obj, RubySymbol):
            self.write_symbol(obj)
        elif isinstance(obj, RubyString):
            if obj.ivars:
                self.buf.write(b'I"')
                self.write_int(len(obj.data))
                self.buf.write(obj.data)
                self.write_int(len(obj.ivars))
                for k, v in obj.ivars:
                    self.write_symbol(k)
                    self.write(v)
            else:
                self.buf.write(b'"')
                self.write_int(len(obj.data))
                self.buf.write(obj.data)
        elif isinstance(obj, list):
            self.buf.write(b"[")
            self.write_int(len(obj))
            for item in obj:
                self.write(item)
        elif isinstance(obj, tuple) and len(obj) == 2 and obj[0] == "HASH":
            items = obj[1]
            self.buf.write(b"{")
            self.write_int(len(items))
            for k, v in items:
                self.write(k)
                self.write(v)
        elif isinstance(obj, RubyObject):
            self.buf.write(b"o")
            self.write_symbol(obj.classname)
            self.write_int(len(obj.ivars))
            for k, v in obj.ivars:
                self.write_symbol(k)
                self.write(v)
        elif isinstance(obj, RubyUserDef):
            self.buf.write(b"u")
            self.write_symbol(obj.classname)
            self.write_int(len(obj.data))
            self.buf.write(obj.data)
        elif isinstance(obj, RubyFloat):
            self.buf.write(b"f")
            self.write_int(len(obj.raw))
            self.buf.write(obj.raw)
        elif isinstance(obj, RubyBignum):
            self.buf.write(b"l" + obj.sign)
            self.write_int(len(obj.data) // 2)
            self.buf.write(obj.data)
        else:
            raise TypeError(f"Cannot marshal {type(obj)}")

    def getvalue(self) -> bytes:
        return self.buf.getvalue()


def marshal_loads(data: bytes):
    return MarshalReader(data).read()


def marshal_dumps(obj) -> bytes:
    w = MarshalWriter()
    w.write(obj)
    return w.getvalue()


# ============================================================================
# RGSSAD v1 reader
# ============================================================================

def read_rgssad(path: pathlib.Path, filter_prefix: str = "Data/") -> dict:
    data = path.read_bytes()
    if not data.startswith(b"RGSSAD\x00"):
        raise ValueError(f"{path.name}: não é um arquivo RGSSAD válido")
    ver = data[7]
    if ver != 1:
        raise ValueError(f"{path.name}: versão RGSSAD {ver} não suportada (esperada: 1)")
    pos = 8
    files = {}
    key = 0xDEADCAFE

    def next_key():
        nonlocal key
        k = key
        key = (key * 7 + 3) & 0xFFFFFFFF
        return k

    while pos < len(data):
        name_len = struct.unpack_from("<I", data, pos)[0] ^ next_key()
        pos += 4
        name_bytes = bytearray()
        for _ in range(name_len):
            name_bytes.append(data[pos] ^ (next_key() & 0xFF))
            pos += 1
        name = name_bytes.decode("utf-8", errors="replace").replace("\\", "/")
        fsize = struct.unpack_from("<I", data, pos)[0] ^ next_key()
        pos += 4
        raw = data[pos : pos + fsize]
        pos += fsize
        if name.startswith(filter_prefix):
            fk = key
            out = bytearray(fsize)
            i = 0
            while i < fsize:
                kb = struct.pack("<I", fk)
                for j in range(4):
                    if i < fsize:
                        out[i] = raw[i] ^ kb[j]
                        i += 1
                fk = (fk * 7 + 3) & 0xFFFFFFFF
            files[name] = bytes(out)
    return files


# ============================================================================
# Helpers for To the Moon lang.dat patching
# ============================================================================

def ruby_utf8(text: str) -> RubyString:
    return RubyString(text.encode("utf-8"), [(RubySymbol(b"E"), True)])


def hash_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def get_hash_val(h, key_name: str):
    kb = key_name.encode("ascii")
    for k, v in h[1]:
        if isinstance(k, RubySymbol) and k.name == kb:
            return v
    return None


def split_en_blocks(en_list):
    msgs = []
    choices = []
    i = 0
    n = len(en_list)
    while i < n:
        c = en_list[i]
        code = c.get("@code")
        if code in (101, 401):
            grp = [c]
            i += 1
            while i < n and en_list[i].get("@code") in (101, 401):
                grp.append(en_list[i])
                i += 1
            msgs.append(grp)
            continue
        if code in (102, 402):
            choices.append(c)
        i += 1
    return [msgs, choices, []]


def build_meta_rxdata(meta_dict: dict) -> bytes:
    pairs = []
    for k, v in meta_dict.items():
        sym = RubySymbol(k.encode("ascii"))
        if isinstance(v, str):
            pairs.append((sym, ruby_utf8(v)))
        elif isinstance(v, list):
            pairs.append((sym, [ruby_utf8(x) for x in v]))
        elif isinstance(v, dict):
            sub = [(int(sk), ruby_utf8(sv)) for sk, sv in v.items()]
            pairs.append((sym, ("HASH", sub)))
        else:
            raise TypeError(f"Tipo não suportado em meta_ptbr.json: {k} -> {type(v)}")
    raw = marshal_dumps(("HASH", pairs))
    assert marshal_loads(raw) is not None
    return raw


def load_translation_map(json_path: pathlib.Path) -> dict:
    entries = json.loads(json_path.read_text(encoding="utf-8"))
    return {e["hash"]: e["pt"] for e in entries}


def find_skeleton_lang_path(zf: zipfile.ZipFile) -> str:
    names = zf.namelist()
    for preferred in ("lang/de/lang.rxdata", "lang/pl/lang.rxdata", "lang/zh-CN/lang.rxdata"):
        if preferred in names:
            return preferred
    for n in names:
        if n.startswith("lang/") and n.endswith("/lang.rxdata") and not n.startswith("lang/pt-BR/"):
            return n
    raise RuntimeError("Nenhum lang/<idioma>/lang.rxdata encontrado em lang.dat")


def find_rgssad_file(minisode_dir: pathlib.Path) -> pathlib.Path:
    rgssads = sorted(minisode_dir.glob("*.rgssad"))
    if not rgssads:
        raise FileNotFoundError(f"Nenhum arquivo .rgssad encontrado em {minisode_dir}")
    return rgssads[0]


def detect_episode(minisode_dir: pathlib.Path, rgssad_path: pathlib.Path, m1_map: dict, m2_map: dict) -> str:
    lname = minisode_dir.name.lower()
    rname = rgssad_path.name.lower()
    if "minisode2" in lname or "minisode 2" in rname:
        return "minisode2"
    if "minisode1" in lname or rname == "game.rgssad":
        return "minisode1"
    # Fallback: match sample strings from RGSSAD
    rg = read_rgssad(rgssad_path, "Data/Map")
    h1 = h2 = 0
    for raw in list(rg.values())[:5]:
        mp = marshal_loads(raw)
        events = mp.get("@events")
        if not events:
            continue
        for _eid, ev in events[1]:
            for pg in ev.get("@pages") or []:
                for cmd in pg.get("@list") or []:
                    if cmd.get("@code") in (101, 401):
                        h = hash_text(cmd.get("@parameters")[0].text())
                        if h in m1_map:
                            h1 += 1
                        if h in m2_map:
                            h2 += 1
    return "minisode2" if h2 > h1 else "minisode1"


def patch_minisode(
    minisode_dir: pathlib.Path,
    episode: str,
    tr_map: dict,
    meta_bytes: bytes,
    dry_run: bool = False,
):
    lang_dat = minisode_dir / "lang.dat"
    if not lang_dat.is_file():
        raise FileNotFoundError(f"lang.dat não encontrado em {minisode_dir}")
    rgssad_path = find_rgssad_file(minisode_dir)

    with zipfile.ZipFile(lang_dat, "r") as zf:
        skel_path = find_skeleton_lang_path(zf)
        skel_lang = marshal_loads(zf.read(skel_path))
        idx_obj = marshal_loads(zf.read("lang/index.rxdata"))

    rg = read_rgssad(rgssad_path, "Data/")
    en_maps = {}
    for fname, raw in rg.items():
        if fname.startswith("Data/Map") and fname[8:11].isdigit():
            en_maps[int(fname[8:11])] = marshal_loads(raw)
    en_ces = marshal_loads(rg["Data/CommonEvents.rxdata"]) if "Data/CommonEvents.rxdata" in rg else []
    en_items = marshal_loads(rg["Data/Items.rxdata"]) if "Data/Items.rxdata" in rg else []

    pt_lang = copy.deepcopy(skel_lang)
    map_ary = get_hash_val(pt_lang, "map_data_ary")
    ce_ary = get_hash_val(pt_lang, "ce_data_ary")
    items_ary = get_hash_val(pt_lang, "items")

    stats = {"translated": 0, "unmatched": 0, "cmds": 0}

    def tr(en_s: str) -> str:
        if not en_s or not en_s.strip():
            return en_s
        h = hash_text(en_s)
        if h in tr_map:
            stats["translated"] += 1
            return tr_map[h]
        stats["unmatched"] += 1
        return en_s

    def translate_triplet(en_list):
        en_trip = split_en_blocks(en_list)
        out_msgs = []
        for grp in en_trip[0]:
            new_grp = []
            for cmd in grp:
                c2 = copy.deepcopy(cmd)
                params = c2.get("@parameters")
                params[0] = ruby_utf8(tr(params[0].text()))
                new_grp.append(c2)
                stats["cmds"] += 1
            out_msgs.append(new_grp)

        out_choices = []
        for cmd in en_trip[1]:
            c2 = copy.deepcopy(cmd)
            code = c2.get("@code")
            params = c2.get("@parameters")
            if code == 102:
                params[0] = [ruby_utf8(tr(ch.text())) for ch in params[0]]
                stats["cmds"] += 1
            elif code == 402:
                params[1] = ruby_utf8(tr(params[1].text()))
                stats["cmds"] += 1
            out_choices.append(c2)

        return [out_msgs, out_choices, []]

    for mid, mdata in enumerate(map_ary):
        if not mdata or mid not in en_maps:
            continue
        en_events = dict(en_maps[mid].get("@events")[1])
        for ev_id, pages in enumerate(mdata):
            if not pages or ev_id not in en_events:
                continue
            en_pages = en_events[ev_id].get("@pages")
            for pidx, pdata in enumerate(pages):
                if pdata:
                    pages[pidx] = translate_triplet(en_pages[pidx].get("@list"))

    for cid, cdata in enumerate(ce_ary):
        if not cdata or cid >= len(en_ces) or not en_ces[cid]:
            continue
        ce_ary[cid] = translate_triplet(en_ces[cid].get("@list"))

    for iid, dit in enumerate(items_ary):
        if not dit or iid >= len(en_items) or not en_items[iid]:
            continue
        eit = copy.deepcopy(en_items[iid])
        eit.set("@name", ruby_utf8(tr(eit.get("@name").text())))
        eit.set("@description", ruby_utf8(tr(eit.get("@description").text())))
        items_ary[iid] = eit

    pt_lang_bytes = marshal_dumps(pt_lang)
    assert marshal_loads(pt_lang_bytes) is not None

    langs_list = get_hash_val(idx_obj, "langs")
    if not any(isinstance(x, RubyString) and x.text() == "pt-BR" for x in langs_list):
        langs_list.append(ruby_utf8("pt-BR"))
    new_index_bytes = marshal_dumps(idx_obj)
    assert marshal_loads(new_index_bytes) is not None

    if dry_run:
        print(
            f"  [DRY-RUN] {episode}: {stats['cmds']} comandos processados, "
            f"{stats['translated']} traduzidos, {stats['unmatched']} sem correspondência."
        )
        return

    backup = minisode_dir / "lang.dat.bak"
    if not backup.exists():
        shutil.copy2(lang_dat, backup)
        print(f"  [BACKUP] Salvo original em {backup}")

    tmp_zip = minisode_dir / "lang.dat.tmp"
    with zipfile.ZipFile(lang_dat, "r") as zin, zipfile.ZipFile(
        tmp_zip, "w", compression=zipfile.ZIP_DEFLATED
    ) as zout:
        for zi in zin.infolist():
            if zi.filename == "lang/index.rxdata" or zi.filename.startswith("lang/pt-BR/"):
                continue
            zout.writestr(zi, zin.read(zi.filename))
        zout.writestr("lang/index.rxdata", new_index_bytes, compress_type=zipfile.ZIP_DEFLATED)
        zout.writestr("lang/pt-BR/", b"", compress_type=zipfile.ZIP_STORED)
        zout.writestr("lang/pt-BR/lang.rxdata", pt_lang_bytes, compress_type=zipfile.ZIP_DEFLATED)
        zout.writestr("lang/pt-BR/meta.rxdata", meta_bytes, compress_type=zipfile.ZIP_DEFLATED)

    # Verify ZIP integrity before atomic swap
    with zipfile.ZipFile(tmp_zip, "r") as zchk:
        bad = zchk.testzip()
        if bad is not None:
            tmp_zip.unlink(missing_ok=True)
            raise RuntimeError(f"ZIP gerado falhou verificação em {bad}")

    os.replace(tmp_zip, lang_dat)
    print(
        f"  [OK] {episode}: lang.dat atualizado ({stats['cmds']} comandos, "
        f"{stats['translated']} traduzidos, {stats['unmatched']} sem correspondência)."
    )


def ensure_font_and_conf(root_dir: pathlib.Path, minisode_dir: pathlib.Path, episode: str, dry_run: bool = False):
    # Locate OpenSans.ttf in gamedata/Fonts if present
    candidates = [
        root_dir / "gamedata" / "Fonts" / "OpenSans.ttf",
        minisode_dir.parent / "gamedata" / "Fonts" / "OpenSans.ttf",
        minisode_dir.parent / "Fonts" / "OpenSans.ttf",
    ]
    src_font = next((p for p in candidates if p.is_file()), None)
    dst_font = minisode_dir / "Fonts" / "OpenSans.ttf"
    if src_font and not dst_font.exists():
        if dry_run:
            print(f"  [DRY-RUN] Copiaria {src_font} -> {dst_font}")
        else:
            dst_font.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src_font, dst_font)
            print(f"  [FONTE] Copiada OpenSans.ttf -> {dst_font}")
    elif not dst_font.exists():
        print(
            f"  [AVISO] OpenSans.ttf não encontrada automaticamente para {episode}. "
            "Se os acentos ficarem estranhos, copie OpenSans.ttf do jogo base para Fonts/."
        )

    # Add fontSub lines to mkxp.conf / conf/mkxp2.conf
    conf_targets = []
    if (minisode_dir / "mkxp.conf").is_file():
        conf_targets.append(minisode_dir / "mkxp.conf")
    if episode == "minisode2" and (root_dir / "conf" / "mkxp2.conf").is_file():
        conf_targets.append(root_dir / "conf" / "mkxp2.conf")

    needed = ["fontSub=Arial>Open Sans", "fontSub=Times New Roman>Open Sans"]
    for cfg in conf_targets:
        text = cfg.read_text(encoding="utf-8", errors="replace")
        missing = [line for line in needed if line not in text]
        if not missing:
            continue
        if dry_run:
            print(f"  [DRY-RUN] Adicionaria {missing} em {cfg}")
            continue
        bak = cfg.with_suffix(cfg.suffix + ".bak")
        if not bak.exists():
            shutil.copy2(cfg, bak)
        sep = "" if text.endswith("\n") else "\n"
        cfg.write_text(text + sep + "\n".join(missing) + "\n", encoding="utf-8")
        print(f"  [CONF] Atualizado fontSub em {cfg}")


def restore_backups(targets: list, root_dir: pathlib.Path, dry_run: bool = False):
    restored = 0
    seen_cfgs = set()
    for _ep, mdir in targets:
        bak = mdir / "lang.dat.bak"
        dst = mdir / "lang.dat"
        if bak.is_file():
            if dry_run:
                print(f"  [DRY-RUN] Restauraria {bak} -> {dst}")
            else:
                shutil.copy2(bak, dst)
                print(f"  [RESTAURADO] {dst}")
            restored += 1
        for cfg in (mdir / "mkxp.conf", root_dir / "conf" / "mkxp2.conf"):
            if cfg in seen_cfgs:
                continue
            seen_cfgs.add(cfg)
            cbak = cfg.with_suffix(cfg.suffix + ".bak")
            if cbak.is_file():
                if dry_run:
                    print(f"  [DRY-RUN] Restauraria {cbak} -> {cfg}")
                else:
                    shutil.copy2(cbak, cfg)
                    print(f"  [RESTAURADO] {cfg}")
                restored += 1
    if restored == 0:
        print("Nenhum backup (.bak) encontrado para restaurar.")


def discover_targets(path_arg: str, m1_map: dict, m2_map: dict):
    if path_arg:
        root = pathlib.Path(path_arg).expanduser().resolve()
    else:
        default_candidates = [
            pathlib.Path("/roms/ports/to_the_moon"),
            pathlib.Path("/roms2/ports/to_the_moon"),
            pathlib.Path("/storage/roms/ports/to_the_moon"),
            pathlib.Path("/mnt/SDCARD/ports/to_the_moon"),
            pathlib.Path.cwd(),
        ]
        root = next(
            (
                c
                for c in default_candidates
                if (c / "minisode1" / "lang.dat").is_file()
                or (c / "minisode2" / "lang.dat").is_file()
                or (c / "lang.dat").is_file()
            ),
            None,
        )
        if root is None:
            raise FileNotFoundError(
                "Pasta do To the Moon não encontrada automaticamente.\n"
                "Informe o caminho como argumento, ex.:\n"
                "  python3 install_ptbr.py /roms/ports/to_the_moon\n"
                "  python install_ptbr.py E:\\ports\\to_the_moon"
            )

    if not root.exists():
        raise FileNotFoundError(f"Caminho não encontrado: {root}")

    targets = []
    if (root / "lang.dat").is_file() and list(root.glob("*.rgssad")):
        rg = find_rgssad_file(root)
        ep = detect_episode(root, rg, m1_map, m2_map)
        targets.append((ep, root))
        return root.parent, targets

    for sub_name in ("minisode1", "minisode2"):
        sub = root / sub_name
        if (sub / "lang.dat").is_file() and list(sub.glob("*.rgssad")):
            rg = find_rgssad_file(sub)
            ep = detect_episode(sub, rg, m1_map, m2_map)
            targets.append((ep, sub))

    if not targets:
        raise FileNotFoundError(
            f"Nenhum Minisode com lang.dat + .rgssad encontrado em: {root}\n"
            "Aponte para a pasta 'to_the_moon' (PortMaster) ou diretamente para 'minisode1'/'minisode2'."
        )
    return root, targets


def main():
    parser = argparse.ArgumentParser(
        description="Instala a tradução PT-BR (não oficial) de To the Moon: Sigmund Minisode 1 & 2."
    )
    parser.add_argument(
        "target",
        nargs="?",
        default=None,
        help="Pasta do To the Moon (ex.: /roms/ports/to_the_moon) ou pasta de um Minisode.",
    )
    parser.add_argument(
        "--restore",
        action="store_true",
        help="Restaura os arquivos originais a partir dos backups (.bak).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Simula a instalação sem modificar nenhum arquivo.",
    )
    parser.add_argument(
        "--no-font",
        action="store_true",
        help="Não copia OpenSans.ttf nem altera fontSub no mkxp.conf.",
    )
    args = parser.parse_args()

    script_dir = pathlib.Path(__file__).resolve().parent
    tr_dir = script_dir / "translations"
    m1_map = load_translation_map(tr_dir / "minisode1_ptbr.json")
    m2_map = load_translation_map(tr_dir / "minisode2_ptbr.json")
    meta_bytes = build_meta_rxdata(json.loads((tr_dir / "meta_ptbr.json").read_text(encoding="utf-8")))

    root_dir, targets = discover_targets(args.target, m1_map, m2_map)
    print(f"Pasta detectada: {root_dir}")
    print(f"Minisodes encontrados: {', '.join(ep for ep, _ in targets)}")

    if args.restore:
        restore_backups(targets, root_dir, dry_run=args.dry_run)
        return

    for ep, mdir in targets:
        print(f"\nProcessando {ep} ({mdir})...")
        tr_map = m1_map if ep == "minisode1" else m2_map
        patch_minisode(mdir, ep, tr_map, meta_bytes, dry_run=args.dry_run)
        if not args.no_font:
            ensure_font_and_conf(root_dir, mdir, ep, dry_run=args.dry_run)

    print("\nConcluído! Ao abrir o Minisode, escolha 'Português (Brasil)' na tela de idiomas.")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"\n[ERRO] {exc}", file=sys.stderr)
        sys.exit(1)
