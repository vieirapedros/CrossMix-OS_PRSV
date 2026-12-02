# RomM Library

App da aba **Apps** (JukaMix / CrossMix OS, TrimUI Smart Pro) para **navegar e baixar jogos do seu servidor [RomM](https://romm.app)** direto para as pastas `Roms/` do cartão. Funciona pela rede local ou pelo **Tailscale**.

## Instalar

Copie a pasta `Apps/RomMLibrary` para o cartão SD (o zip já vem com o caminho certo: extraia na raiz do cartão, mesclando). Reabra a aba Apps.

## Primeiro uso

1. Ligue o Tailscale (se o RomM estiver na sua tailnet): **System Tools → NETWORK → Tailscale**.
2. Abra **RomM Library**. O assistente pede:
   - **Servidor**: `http://100.x.y.z:8080` (IP do Tailscale do NAS) ou `http://nome-do-nas:porta`. O app aceita `http`/`https`, com ou sem `/api` no fim.
   - **Login**: usuário e senha, ou um **token de API** (RomM → Perfil → *Client API Tokens*; começa com `rmm_`).
3. Ele testa a conexão e mostra a versão do RomM e quantas plataformas encontrou.

Dentro do Tailscale o tráfego já é criptografado; `http://` é o jeito mais simples. Se usar `https://` com certificado próprio e der erro, ligue *Aceitar certificado HTTPS inválido* nas Configurações.

## Usando

- **Explorar plataformas** → escolha a plataforma → lista paginada (A–Z). No topo: `[ Buscar... ]` (dentro da plataforma) e `[ Ir para a letra... ]`.
- **Buscar jogo** no menu principal procura em todas as plataformas.
- `* ` na frente do nome = o jogo já está no cartão.
- Escolha o jogo → **Baixar para o cartão SD**. Aparece o progresso; **B para** e o download pode ser **retomado** depois (basta baixar de novo).
- Terminando, o app apaga o cache da lista da pasta (`*_cache*.db`); se o jogo não aparecer, reinicie o MainUI.
- **Excluir do cartão SD**: na tela de um jogo que já está no cartão aparece essa opção (útil para ROM quebrada ou que não abre). Pede confirmação (A: sim, B: não) e mostra o que será apagado. Só apaga o que o app baixou; **saves e estados de jogo não são apagados**. Também limpa restos de download desse jogo e o cache da lista (`*_cache*.db`), para ele sumir da lista do emulador.

### Para qual pasta vai?

O app conhece as plataformas comuns (GBA→`Roms/GBA`, SNES→`Roms/SFC`, Mega Drive→`Roms/MD`, PlayStation→`Roms/PS`…; tabela em `data/platform_map.tsv`). Para as que não conhece (ex.: *Arcade*, *GameCube*) ele **pergunta uma vez** e lembra. *Configurações → Esquecer pastas lembradas* zera isso. Obs.: no CrossMix `Roms/NGC` é Neo Geo Pocket Color, não GameCube.

Jogos de vários arquivos (ex.: PS1 `.cue` + `.bin`) chegam em ZIP e são extraídos para a pasta. ROMs que já são um `.zip` (arcade) ficam intactas. Caracteres que o cartão FAT/exFAT não aceita (`: * ? " < > | / \`) viram `_` no nome do arquivo.

## Arquivos

| O quê | Onde |
|---|---|
| Lista de arquivos de cada jogo baixado | `Data/romm/dl/<id>.lst` (linhas `pasta<TAB>item`); é o que a opção Excluir usa |
| Config (URL, login, token, pastas lembradas) | `Data/romm/config.json` — **texto puro, não versione** (já está no `.gitignore`) |
| Log | `System/logs/romm_library.log` (nunca contém senha/token) |
| Exemplo de config | `Apps/RomMLibrary/config.example.json` |

Chaves do `config.json` (todas texto): `base_url`, `token`, `username`, `password`, `page_size` (5–100), `lang` (`pt`/`en`), `ui_encoding` (`latin1`/`utf8`: como o `selector` desenha acentos; o app pergunta na primeira abertura e *Configurações → Acentos na tela* refaz), `insecure` (`1` aceita certificado inválido), `font_size` (opcional, tamanho de fonte das listas).

## Se algo der errado

| Sintoma | O que fazer |
|---|---|
| O app não abre | Veja `System/logs/romm_library.log`: a 1ª linha (`launch.sh iniciou`) mostra se o script chegou a rodar. |
| "Não encontrei o servidor" | O nome (MagicDNS) não resolve no aparelho. Use o IP `100.x.y.z`. O app também tenta resolver o nome pelo próprio Tailscale. |
| "Não consegui conectar" | Servidor desligado, porta errada, ou Tailscale parado (o app avisa o estado do Tailscale). |
| "Login recusado" | Usuário/senha ou token errados. O app tenta também o login OAuth caso o Basic seja recusado. |
| Download parou / caiu | Baixe o mesmo jogo de novo: continua de onde parou. *Configurações → Apagar downloads incompletos* limpa restos. |
| Jogo baixado não aparece com "Excluir" | O app só sabe excluir o que baixou: cada download grava a lista de arquivos em `Data/romm/dl/<id>.lst`. Jogos de **arquivo único** baixados antes dessa lista existir são reconhecidos pelo nome; jogos de **vários arquivos** (ZIP) baixados antes dela não: baixe-o de novo uma vez (sobrescreve) e a opção passa a aparecer. |
| "Sem espaço livre" | O app confere o espaço antes (e dobra a conta para jogos extraídos de ZIP). |
| Acento errado ou quadradinhos no texto | O progresso do download usa o `infoscreen` do sistema, que só desenha **uma linha** em Latin-1: o app mostra `título... - 45% ... - B: parar`, cortando o título com `...`. Avisos e confirmações usam o `selector` (vários parágrafos). Se os acentos saírem tortos, vá em *Configurações → Acentos na tela* e escolha a linha que aparece certa (grava `ui_encoding`). Caracteres que a fonte não tem viram ASCII ou `?` (`lib/screentext.awk`, `data/latin1.tsv`). Se ainda aparecer algo estranho, tire uma foto da tela. |

## Limitações

- Endereços IPv6 literais não são suportados.
- Os arquivos não são verificados por hash: o app só confere o tamanho esperado.
- Feito para a API do RomM 4.x. Se uma rota de download não existir na sua versão, o app tenta as outras duas conhecidas.

## Desenvolvimento

`bash tests/romm_library/run.sh` roda testes unitários e de ponta a ponta contra um servidor RomM simulado (`tests/romm_library/mock_server.py`) com `selector`, teclado virtual e `infoscreen` simulados. Precisa de `python3`, `jq`, `curl` e `dash`. Isso **não substitui** teste no aparelho.

## Interface PortMaster (padrão)

A lista de plataformas, jogos e avisos usa uma tela própria em PySDL2 (`lib/ui_pm.py`), com o visual do
PortMaster: fundo escuro, fonte Inter (tema `hiviz` do PortMaster), destaque dourado e rolagem suave.
Ela precisa de `Apps/PortMaster/PortMaster/themes/hiviz/Inter-Medium.otf` e de `System/bin/python3.11`.

- **Configurações → Interface** (item 11) volta para a tela clássica (`selector`) e vice-versa; a escolha
  fica em `Data/romm/config.json` como `"ui": "classic"` ou `"ui": "portmaster"`.
- Se a tela nova não puder abrir (sem python, sem fonte, sem SDL), o app usa o `selector` e registra o
  motivo em `System/logs/romm_library.log`.
- Os **avisos** e **confirmações** (até 4 opções e texto longo) também usam a tela nova.
- A **tela de progresso do download** continua no `infoscreen` do sistema.
- Controles: D-pad move, A escolhe, B volta, L/R muda de página. Sem controle de jogo reconhecido, o SDL
  usa o joystick cru (botão 0 = A, botão 1 = B).

Testes sem aparelho: `sh tests/romm_ui/run.sh` (lógica da lista, desenho com a fonte real e o fallback).
**Não substitui teste no aparelho:** o mapeamento dos botões e a fluidez só são confirmados no Trimui.

