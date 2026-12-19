# Planejá — plano do projeto

Projeto pessoal, 100% local, para Linux (GNOME). Objetivo: organizar a vida
com o mínimo de esforço semanal.

## Ideia central

1. Cadastro **atividades fixas** uma vez (Cozinhar, Limpar a casa, Lavar
   banheiro…), cada uma com duração padrão e cor.
2. Monto a semana encaixando essas atividades nos dias, com poucos cliques.
3. O app **aprende** os horários habituais de cada atividade em cada dia da
   semana e, nas semanas seguintes, **sugere a semana pronta**. Eu só
   confirmo (ou desmarco o que não quero).

## Escopo do MVP (v0.1)

| Área | O que entra |
|---|---|
| Atividades | criar, editar, excluir; nome, duração padrão, cor |
| Semana | visão de 7 colunas (seg→dom), navegar semanas, botão "Hoje" |
| Blocos | adicionar em um dia (horário + duração), editar, excluir, marcar como feito ou pulado |
| Sugestões | "Sugerir semana": lista o que o algoritmo propõe, tudo pré-marcado, confirmar em um clique |
| Dados | SQLite local em `~/.local/share/planeja/planeja.db` |
| Instalação | atalho no menu do GNOME via `./install.sh` |

Fora do MVP (ideias para depois): notificações, recorrência manual
("toda terça"), metas/pontuação, exportar para .ics, visão mensal,
sincronização entre máquinas.

## Arquitetura

- **Python 3 + GTK4 + libadwaita** (PyGObject). Já vem no Ubuntu/GNOME,
  sem dependências externas, visual nativo.
- **SQLite** (módulo padrão `sqlite3`).
- Camadas:
  - `planeja/db.py` — esquema e acesso a dados.
  - `planeja/suggest.py` — algoritmo puro, sem GTK, testável.
  - `planeja/ui/` — janelas e diálogos.
- Testes com `unittest` (sem dependências): `python3 -m unittest`.

### Modelo de dados

- `activity(id, name, duration_min, color, archived)`
- `entry(id, activity_id, date, start_min, duration_min, status, origin)`
  - `status`: `planned` | `done` | `skipped`
  - `origin`: `manual` | `suggested`

## Algoritmo de sugestão

Para cada atividade e cada dia da semana (seg…dom):

1. **Janela**: as últimas 8 semanas antes da semana-alvo. Só contam as
   semanas em que usei o app (ao menos um bloco), para semanas de férias
   ou sem uso não "apagarem" o hábito.
2. **Peso por recência**: semana de idade *k* pesa `0,85^k`; hábitos
   recentes valem mais.
3. **Agrupamento de horários**: os horários de início são agrupados quando
   estão a até 60 min um do outro. Assim "Cozinhar às 12h e às 19h" vira
   dois hábitos distintos no mesmo dia.
4. **Quantos horários sugerir**: o maior entre (a) quantas vezes a
   atividade costuma acontecer naquele dia (mediana ponderada da contagem
   por semana) e (b) quantos grupos aparecem, sozinhos, em ≥ 50% das
   semanas. Se der zero, a atividade não é sugerida nesse dia.
5. **Quais horários**: os grupos competem por recência forte (peso
   `0,6^k`). Se o hábito **mudou de horário** (ex.: academia passou das 7h
   para as 18h), duas semanas seguidas no horário novo bastam para a
   sugestão acompanhar. Uma exceção isolada não derruba o hábito antigo.
6. **Horário e duração**: mediana ponderada dos horários e das durações
   reais, arredondada para 5 min.
7. **Encaixe**: sugestões de maior confiança entram primeiro. Se
   colidirem com algo já marcado, o app tenta deslocar até ±90 min para a
   folga mais próxima; se não couber, a sugestão aparece desmarcada com
   aviso de conflito.
8. Não sugere o que já está na semana (mesma atividade, mesmo dia, até
   90 min de diferença).

Blocos marcados como **pulados** não contam como hábito.

Com uma única semana de histórico, a sugestão equivale a "copiar a semana
passada"; com mais semanas, ela filtra o que foi exceção.

## Etapas

1. ✅ Plano e estrutura do projeto.
2. ✅ Banco e modelo de dados.
3. ✅ Algoritmo de sugestões + testes.
4. ✅ Interface: semana, atividades, diálogos.
5. ✅ Instalação no menu do GNOME.
6. ⏳ Uso real por 2–3 semanas → ajustar limiares (50%, 60 min, 0,85).
7. ⏳ Próximas features (lista "Fora do MVP").

## Riscos e decisões

- **Limiares fixos** podem não servir para mim; ficam como constantes no
  topo de `suggest.py`, fáceis de ajustar após uso real.
- **Fuso/horário de verão**: tudo é guardado como data local + minutos
  do dia, sem fuso. Para uso pessoal num único lugar, isso basta.
- **Backup**: o banco é um arquivo só; basta copiar
  `~/.local/share/planeja/planeja.db`.
