# Publicar o Planejá na loja do Ubuntu

A loja do Ubuntu (App Center) mostra apps no formato **Snap**, publicados pela
Snap Store (snapcraft.io). Publicar é gratuito.

## O que já está pronto no projeto

| Arquivo | Para quê |
|---|---|
| `snap/snapcraft.yaml` | Receita do Snap (base core24 + extensão GNOME, com GTK 4 e libadwaita 1.7) |
| `data/io.github.brendo_garagem.Planeja.metainfo.xml` | Ficha da loja: nome, resumo, descrição, licença, capturas |
| `data/io.github.brendo_garagem.Planeja.desktop` | Atalho no menu |
| `data/io.github.brendo_garagem.Planeja.svg` | Ícone |
| `data/screenshots/` | Capturas usadas pela ficha |
| `data/fonts/` | Fonte Archivo (licença SIL OFL, `data/fonts/OFL.txt`), carregada pelo próprio app |
| `LICENSE` | GPL-3.0 |

Identificador do app: `io.github.brendo_garagem.Planeja`. Nome na loja: `planeja`
(livre em 19/12/2026).

## Passo a passo

1. **Subir o código** para `github.com/brendo-garagem/planeja`, como repositório
   **público**. As capturas da ficha são lidas de lá.
2. **Criar a conta na Snap Store**: entre em https://snapcraft.io com uma conta
   Ubuntu One e aceite o contrato de desenvolvedor.
3. **Reservar o nome**: em https://snapcraft.io/register, registre `planeja`.
4. **Ligar o build automático**: em https://snapcraft.io/planeja/builds, conecte o
   GitHub e escolha o repositório `brendo-garagem/planeja`. A cada envio para a
   branch `main`, o snapcraft.io compila o snap para amd64 e arm64.
5. **Publicar**: quando o primeiro build terminar, em
   https://snapcraft.io/planeja/releases, mova a revisão para o canal **stable**.
6. **Caprichar na página da loja**: em https://snapcraft.io/planeja/listing,
   envie as capturas de `data/screenshots/`, escolha a categoria
   **Productivity** e confira o texto.

Depois disso, qualquer pessoa instala pelo App Center ou com:

```bash
sudo snap install planeja
```

## Testar o snap no próprio computador (opcional)

```bash
sudo snap install snapcraft --classic
```

```bash
snapcraft pack
```

```bash
sudo snap install --dangerous ./planeja_0.1.0_amd64.snap
```

## Observações

- Dentro do snap, os dados ficam separados dos da versão instalada pelo
  `install.sh` (em `~/snap/planeja/`). Use uma versão só.
- Para lançar uma versão nova: mude `version` em `snap/snapcraft.yaml`, adicione
  um `<release>` no metainfo e envie para o GitHub.
