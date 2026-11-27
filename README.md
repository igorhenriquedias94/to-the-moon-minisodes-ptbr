# To the Moon: Sigmund Minisode 1 & 2 — Tradução PT-BR

Tradução não oficial (de fã) em **Português do Brasil** para os dois episódios especiais de *To the Moon*:
- **Sigmund Minisode 1** (623 linhas únicas de diálogo, escolhas, itens e anotações)
- **Sigmund Minisode 2** (567 linhas únicas de diálogo e escolhas)

A tradução é injetada de forma nativa no arquivo `lang.dat` do jogo — mantendo todos os idiomas originais (`English`, `Deutsch`, `Polski`, `简体中文`) e adicionando **`Português (Brasil)`** diretamente no menu inicial de seleção de idioma.

> **Aviso Legal:** Este repositório **não contém** arquivos, imagens, áudios, executáveis ou textos originais em inglês de *To the Moon*. Ele contém apenas os textos traduzidos em PT-BR (mapeados por hash) e o script instalador. É obrigatório possuir uma cópia legítima do jogo (Steam, GOG ou Humble Bundle). *To the Moon* pertence à **Freebird Games**.

---
## Fotos rodando no R36S
<p align="center">
      <img width="400" alt="Seleção de idioma Português (Brasil) no R36S"
      src="https://github.com/user-attachments/assets/9ba5caeb-8b8c-4c6d-b38f-420ae318cbd5" />
      <img width="400" alt="Diálogo em PT-BR rodando no R36S"
      src="https://github.com/user-attachments/assets/a0fd6743-50ce-40a4-b99e-da21c7242b8e" />
    </p>

---

## Compatibilidade

| Plataforma | Compatível? | Observações |
| :--- | :---: | :--- |
| **PortMaster** (R36S, Anbernic, Powkiddy, TrimUI, Miyoo, etc.) | Sim | Funciona direto no console (via SSH) ou plugando o cartão SD no PC |
| **PC — Linux / macOS** (Steam, GOG, Humble — versão `mkxp`) | Sim | Usa o mesmo formato `lang.dat` + `mkxp.conf` |
| **PC — Windows** (versões com `lang.dat` / `mkxp`) | Sim | Use `install_windows.bat` ou `python install_ptbr.py` |
| **Consoles (Switch / PS5) e Mobile** | Não | Engine e formato diferentes |

---

## Como Instalar

### Opção 1 — PortMaster via cartão SD no PC (Windows / macOS / Linux)
1. Coloque o cartão SD do portátil no computador e localize a pasta `ports/to_the_moon` (ex.: `E:\ports\to_the_moon`).
2. **No Windows:** dê dois cliques em `install_windows.bat`, cole (ou arraste) o caminho da pasta `to_the_moon` e pressione Enter.
3. **No Linux / macOS:** abra o terminal na pasta deste repositório e execute:
   ```bash
   python3 install_ptbr.py /caminho/para/ports/to_the_moon
   ```

### Opção 2 — Diretamente no portátil (via SSH / Terminal)
Copie esta pasta para o portátil (ex.: `/tmp/ttm-ptbr`) e rode:
```bash
chmod +x install_portmaster.sh
./install_portmaster.sh
```
O script detecta automaticamente `/roms/ports/to_the_moon`, `/roms2/ports/to_the_moon` ou `/storage/roms/ports/to_the_moon`. Se estiver em outro caminho, passe-o como argumento:
```bash
./install_portmaster.sh /seu/caminho/to_the_moon
```

### Opção 3 — PC (Steam / GOG / Humble com `lang.dat`)
Aponte para a pasta raiz do jogo ou diretamente para a pasta `minisode1` ou `minisode2`:
```bash
python3 install_ptbr.py "/caminho/para/To the Moon/minisode1"
python3 install_ptbr.py "/caminho/para/To the Moon/minisode2"
```

---

## Como ativar no jogo
1. Inicie **Minisode 1** ou **Minisode 2**.
2. Na tela de seleção de idioma que aparece ao abrir o jogo, selecione **`Português (Brasil)`**.

---

## O que o instalador faz automaticamente
1. Cria backup dos arquivos originais (`lang.dat.bak` e `mkxp2.conf.bak`) antes de qualquer alteração.
2. Lê os textos em inglês diretamente do seu `.rgssad` original e gera `lang/pt-BR/lang.rxdata` e `lang/pt-BR/meta.rxdata`.
3. Registra `pt-BR` em `lang/index.rxdata` dentro do `lang.dat` sem apagar os outros idiomas.
4. Copia a fonte `OpenSans.ttf` do jogo principal (`gamedata/Fonts/OpenSans.ttf`) para `minisode1/Fonts/` e `minisode2/Fonts/` e configura `fontSub` no `mkxp2.conf` para garantir acentos nítidos (`á, é, í, ó, ú, ã, õ, ç, â, ê, ô`).
5. Verifica a integridade do arquivo ZIP antes de substituir o original.

### Como desinstalar / restaurar backup
```bash
python3 install_ptbr.py /caminho/para/to_the_moon --restore
```

### Modo de simulação (sem alterar arquivos)
```bash
python3 install_ptbr.py /caminho/para/to_the_moon --dry-run
```

---

## Contribuindo com revisões
Todas as falas estão em texto simples UTF-8 nos arquivos:
- `translations/minisode1_ptbr.json`
- `translations/minisode2_ptbr.json`
- `translations/meta_ptbr.json`

Se encontrar qualquer erro de digitação, corte de texto ou sugestão de melhoria, basta abrir uma *Issue* ou *Pull Request* preservando os códigos do RPG Maker (`\ignr`, `\e[...]`, `\nm[...]`, `\.`, `\|`, `\w[...]`, `\i`, etc.) e mantendo as linhas de diálogo curtas (até ~54 caracteres visíveis).

---

## English Summary
Unofficial Brazilian Portuguese (`pt-BR`) fan translation and zero-dependency Python 3 installer for **To the Moon: Sigmund Minisode 1 & 2** (`mkxp` / PortMaster / Steam / GOG builds using `lang.dat`).

- **No copyrighted game assets or original English script included** — translations are matched by SHA-256 hash against the user's legally owned `.rgssad` archive and injected cleanly into `lang.dat` as a native language entry (`Português (Brasil)`).
- Automatically backs up `lang.dat` (`lang.dat.bak`), copies `OpenSans.ttf` from the base game for crisp accents, and supports `--dry-run` and `--restore`.
- Usage: `python3 install_ptbr.py /path/to/to_the_moon`
