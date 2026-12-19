# Planejá

Planner semanal para Linux (GNOME), 100% local. Você cadastra suas
**atividades fixas** (cozinhar, limpar a casa, lavar banheiro…) com
duração definida, monta a semana em poucos cliques e, a partir da segunda
semana, o app **sugere a semana pronta** com base nos seus horários
habituais. É só confirmar.

Plano, decisões e explicação do algoritmo: [PLANO.md](PLANO.md).

## Requisitos

Ubuntu/GNOME recente já traz tudo: Python 3.10+, GTK 4.12+, libadwaita
1.6+ e PyGObject. Se faltar algo:

```bash
sudo apt install python3-gi gir1.2-gtk-4.0 gir1.2-adw-1
```

## Usar

```bash
./install.sh          # adiciona "Planejá" ao menu do GNOME
python3 -m planeja    # ou rodar direto da pasta, sem instalar
```

Experimentar com quatro semanas de rotina fictícia (banco separado, não
mexe nos seus dados):

```bash
python3 scripts/demo.py
```

## Como funciona no dia a dia

1. **Atividades**: ajuste a lista inicial (duração padrão e cor).
2. **Semana**: clique em **+** em um dia para adicionar um bloco. O
   horário já vem preenchido com o seu habitual, quando existe.
3. Marque o ✓ quando fizer. Para "não fiz", abra o bloco e mude a
   situação para **Pulado**. Pulados não viram hábito.
4. Na semana seguinte, use **Sugerir semana**, revise a lista e
   **Confirme**. Errou? Use **Desfazer** no aviso.

Atalhos: `Ctrl+←` / `Ctrl+→` trocam de semana, `Ctrl+T` volta para hoje,
`Ctrl+Q` fecha.

## Dados e backup

Tudo fica em `~/.local/share/planeja/planeja.db` (SQLite). Para fazer
backup, basta copiar esse arquivo.

## Desenvolvimento

```bash
python3 -m unittest -v   # testes do algoritmo e do banco
```

```
planeja/
  db.py         banco SQLite e modelos
  suggest.py    algoritmo de sugestões (puro, sem GTK)
  timeutil.py   datas e horários
  ui/           janela, semana, atividades, diálogos
scripts/demo.py dados de demonstração
tests/          unittest
```

Os limiares do algoritmo (janela de 8 semanas, 50% de frequência,
agrupamento de 60 min…) são constantes no topo de `planeja/suggest.py`.

> Se o projeto ficar no disco externo, ele precisa estar montado para o
> app abrir pelo menu.
