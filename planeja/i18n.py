"""Idioma da interface: português se o Linux estiver em português; inglês em qualquer outro.

Os textos do código são escritos em português (a chave) e traduzidos aqui para inglês.
Para testar outro idioma sem mudar o sistema: PLANEJA_LANG=en planeja
"""

from __future__ import annotations

import os


def detect_language() -> str:
    forced = os.environ.get("PLANEJA_LANG")
    if forced:
        return "pt" if forced.lower().startswith("pt") else "en"
    for var in ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG"):
        value = os.environ.get(var, "")
        first = value.split(":")[0].strip()
        if first and first not in ("C", "POSIX"):
            return "pt" if first.lower().startswith("pt") else "en"
    return "en"


LANG = detect_language()

EN = {
    # semana
    "BLOCOS": "BLOCKS",
    "PLANEJADO": "PLANNED",
    "FEITOS": "DONE",
    "Semana anterior (Ctrl+←)": "Previous week (Ctrl+←)",
    "Próxima semana (Ctrl+→)": "Next week (Ctrl+→)",
    "Hoje": "Today",
    "Ir para esta semana (Ctrl+T)": "Go to this week (Ctrl+T)",
    "Montar a semana com base nos seus horários habituais": "Plan the week from your usual times",
    "Sugerir semana": "Suggest week",
    "Adicionar bloco": "Add block",
    "Adicionar": "Add",
    "livre": "free",
    "Feito": "Done",
    "Planejado": "Planned",
    "Pulado": "Skipped",
    "{status} · veio de sugestão": "{status} · from a suggestion",
    "{status} — clique para editar": "{status} — click to edit",
    "Marcar como feito": "Mark as done",
    "Semana {num} · {when}": "Week {num} · {when}",
    # diálogo de bloco
    "Salvar": "Save",
    "Cancelar": "Cancel",
    "Editar bloco": "Edit block",
    "Novo bloco": "New block",
    "Atividade": "Activity",
    "Cor": "Color",
    "Outra cor": "Other color",
    "Dia": "Day",
    "Início (ex.: 7:30)": "Start (e.g. 7:30)",
    "Duração (minutos)": "Duration (minutes)",
    "Situação": "Status",
    "Excluir bloco": "Delete block",
    "A nova cor vale para todos os blocos de “{name}”.": "The new color applies to every “{name}” block.",
    "“{name}” é nova: ela vai ser salva nas suas atividades com a duração abaixo.":
        "“{name}” is new: it will be saved to your activities with the duration below.",
    "Digite qualquer atividade ou escolha uma das salvas.": "Type any activity or pick a saved one.",
    "Termina às {time}": "Ends at {time}",
    "Passa da meia-noite": "Goes past midnight",
    "Atenção: sobrepõe “{name}” ({time})": "Heads up: overlaps “{name}” ({time})",
    "“{name}” salva nas suas atividades": "“{name}” saved to your activities",
    "Bloco excluído": "Block deleted",
    # atividades
    "Editar atividade": "Edit activity",
    "Nova atividade": "New activity",
    "Nome": "Name",
    "Duração padrão (minutos)": "Default duration (minutes)",
    "Excluir atividade": "Delete activity",
    "Excluir “{name}”?": "Delete “{name}”?",
    "Ela some da lista e das sugestões. Os blocos que você já registrou continuam na agenda.":
        "It leaves the list and the suggestions. Blocks you already logged stay in your planner.",
    "Excluir": "Delete",
    "“{name}” excluída": "“{name}” deleted",
    "Suas atividades": "Your activities",
    "Tudo o que você já escreveu no planner, com a cor e a duração padrão. Toque em uma para mudar o nome, a cor ou a duração.":
        "Everything you have written in your planner, with its color and default duration. Select one to change its name, color or duration.",
    "Nova": "New",
    "Nada aqui ainda. As atividades aparecem quando você escreve um bloco na semana.":
        "Nothing here yet. Activities show up when you write a block in your week.",
    "Duração padrão: {duration}": "Default duration: {duration}",
    # sugestões
    "Sugestões da semana": "Week suggestions",
    "Ainda aprendendo a sua rotina": "Still learning your routine",
    "O Planejá sugere a semana depois de {needed} semanas planejadas, para entender a sua rotina. Você tem {have}.":
        "Planejá suggests your week after {needed} planned weeks, so it can learn your routine. You have {have}.",
    "Falta 1 semana.": "1 more week to go.",
    "Faltam {n} semanas.": "{n} more weeks to go.",
    "Nada para sugerir": "Nothing to suggest",
    "Tudo o que você costuma fazer já está nesta semana (ou os dias já passaram).":
        "Everything you usually do is already in this week (or those days have passed).",
    "visto em 1 semana": "seen in 1 week",
    "visto em {n} semanas": "seen in {n} weeks",
    "movido de {time}": "moved from {time}",
    "⚠ conflita com outro bloco": "⚠ overlaps another block",
    "Confirmar": "Confirm",
    "Confirmar {n}": "Confirm {n}",
    "Marcar todas": "Select all",
    "Desmarcar todas": "Select none",
    "{n} de {total} selecionadas": "{n} of {total} selected",
    "1 bloco adicionado": "1 block added",
    "{n} blocos adicionados": "{n} blocks added",
    # janela e app
    "Semana": "Week",
    "Atividades": "Activities",
    "Preferências": "Preferences",
    "Sair": "Quit",
    "Menu": "Menu",
    "Desfazer": "Undo",
    "O Planejá continua aberto": "Planejá is still running",
    "Ele fica em segundo plano para avisar dos blocos. Para sair de vez, use Ctrl+Q.":
        "It stays in the background to remind you of your blocks. To quit for good, press Ctrl+Q.",
    "Bloco": "Block",
    # preferências
    "Na hora": "On time",
    "{n} minutos antes": "{n} minutes before",
    "Lembretes": "Reminders",
    "Um aviso com som antes de cada bloco planejado. Dá para marcar como feito direto pelo aviso.":
        "A notification with sound before each planned block. You can mark it as done right from the notification.",
    "Avisar antes de cada bloco": "Remind me before each block",
    "Quando avisar": "When to remind",
    "Som": "Sound",
    "Ouvir": "Play",
    "Segundo plano": "Background",
    "Os lembretes só chegam enquanto o Planejá está aberto ou rodando em segundo plano.":
        "Reminders only arrive while Planejá is open or running in the background.",
    "Continuar rodando ao fechar a janela": "Keep running when the window is closed",
    "Para sair de vez, use Sair no menu ou Ctrl+Q": "To quit for good, use Quit in the menu or Ctrl+Q",
    "Abrir ao entrar no computador": "Open when I log in",
    "Começa escondido, só para avisar dos blocos": "Starts hidden, just to send reminders",
    # conta
    "Pronto!": "All set!",
    "Não deu certo": "That didn't work",
    "Pode fechar esta aba e voltar para o Planejá.": "You can close this tab and go back to Planejá.",
    "O login foi cancelado ou recusado. Volte para o Planejá e tente de novo.":
        "Sign-in was cancelled or declined. Go back to Planejá and try again.",
    "Outro login já está em andamento. Termine ou feche a aba aberta e tente de novo.":
        "Another sign-in is already in progress. Finish it or close the open tab and try again.",
    "O tempo do login acabou. Tente de novo.": "Sign-in timed out. Try again.",
    "Não foi possível falar com o servidor de contas. Confira a internet e tente de novo.":
        "Couldn't reach the account server. Check your internet connection and try again.",
    "Você entrou como {who}": "Signed in as {who}",
    "O Google recusou o login. Tente de novo em instantes.": "Google declined the sign-in. Try again in a moment.",
    "O login não pôde ser confirmado. Tente de novo.": "The sign-in couldn't be confirmed. Try again.",
    "Não foi possível falar com o Google. Confira a internet e tente de novo.": "Couldn't reach Google. Check your internet connection and try again.",
    "Conta": "Account",
    "Opcional. Por enquanto a conta só identifica você; sincronizar entre aparelhos chega numa próxima versão.":
        "Optional. For now your account only identifies you; syncing across devices is coming in a future version.",
    "Conectado com o Google": "Signed in with Google",
    "Sair da conta": "Sign out",
    "Você está usando o Planejá sem conta": "You're using Planejá without an account",
    "Entrar com o Google": "Sign in with Google",
    "Organize a sua semana": "Organize your week",
    "Escreva o que você precisa fazer, no dia e no horário que quiser, e dê uma cor para cada coisa. Depois de um mês planejando, o Planejá entende a sua rotina e sugere a semana pronta: você só confirma.":
        "Write down what you need to do, on the day and time you choose, and give each thing a color. After one month of planning, Planejá understands your routine and suggests your week: you just confirm.",
    "Continuar com o Google": "Continue with Google",
    "Continuar sem conta": "Continue without an account",
    "Começar": "Get started",
    "A conta é opcional e você pode entrar depois, nas Preferências. Por enquanto ela só identifica você; sincronizar entre aparelhos chega numa próxima versão.":
        "An account is optional and you can sign in later in Preferences. For now it only identifies you; syncing across devices is coming in a future version.",
    # cores
    "Vermelho": "Red",
    "Laranja": "Orange",
    "Amarelo": "Yellow",
    "Verde": "Green",
    "Verde-água": "Teal",
    "Azul-claro": "Light blue",
    "Azul": "Blue",
    "Roxo": "Purple",
    "Rosa": "Pink",
    "Marrom": "Brown",
    "Cinza": "Gray",
    # sons
    "Sino": "Bell",
    "Marimba": "Marimba",
    "Suave": "Soft",
    "Sem som": "No sound",
    # lembretes
    "Começa agora": "Starting now",
    "Começa em 1 minuto": "Starts in 1 minute",
    "Começa em {n} minutos": "Starts in {n} minutes",
}

WEEKDAYS = {
    "pt": ["Segunda", "Terça", "Quarta", "Quinta", "Sexta", "Sábado", "Domingo"],
    "en": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"],
}
WEEKDAYS_LONG = {
    "pt": ["Segunda-feira", "Terça-feira", "Quarta-feira", "Quinta-feira", "Sexta-feira", "Sábado", "Domingo"],
    "en": WEEKDAYS["en"],
}
MONTHS = {
    "pt": ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho",
           "agosto", "setembro", "outubro", "novembro", "dezembro"],
    "en": ["January", "February", "March", "April", "May", "June", "July",
           "August", "September", "October", "November", "December"],
}
MONTHS_SHORT = {
    "pt": ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"],
    "en": ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
}


def _(text: str) -> str:
    """Traduz um texto da interface para o idioma do sistema."""
    return text if LANG == "pt" else EN.get(text, text)
