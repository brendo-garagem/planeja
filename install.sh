#!/usr/bin/env bash
# Instala o Planejá no menu do GNOME (só para o usuário atual, sem sudo).
# Desinstalar: ./install.sh --remove
set -euo pipefail

APP_ID="io.github.brendo_garagem.Planeja"
PROJECT="$(cd "$(dirname "$0")" && pwd)"
BIN="$HOME/.local/bin/planeja"
DESKTOP="$HOME/.local/share/applications/$APP_ID.desktop"
ICON="$HOME/.local/share/icons/hicolor/scalable/apps/$APP_ID.svg"
FONT_DIR="$HOME/.local/share/fonts"
FONT="Archivo[wdth,wght].ttf"

if [[ "${1:-}" == "--remove" ]]; then
    rm -f "$BIN" "$DESKTOP" "$ICON"
    update-desktop-database "$HOME/.local/share/applications" 2>/dev/null || true
    echo "Planejá removido do menu. Seus dados continuam em ~/.local/share/planeja/."
    exit 0
fi

mkdir -p "$(dirname "$BIN")" "$(dirname "$DESKTOP")" "$(dirname "$ICON")"

cat > "$BIN" <<EOF
#!/usr/bin/env bash
if [ ! -d "$PROJECT/planeja" ]; then
    notify-send "Planejá" "Pasta do projeto não encontrada (o disco Develope está montado?)" 2>/dev/null
    echo "Pasta do projeto não encontrada: $PROJECT" >&2
    exit 1
fi
export PYTHONPATH="$PROJECT\${PYTHONPATH:+:\$PYTHONPATH}"
exec python3 -m planeja "\$@"
EOF
chmod +x "$BIN"

cp "$PROJECT/data/$APP_ID.svg" "$ICON"

# fonte da identidade (Archivo, licença SIL OFL 1.1: data/fonts/OFL.txt)
mkdir -p "$FONT_DIR"
cp "$PROJECT/data/fonts/$FONT" "$FONT_DIR/$FONT"
fc-cache -f "$FONT_DIR" >/dev/null 2>&1 || true

cat > "$DESKTOP" <<EOF
[Desktop Entry]
Type=Application
Name=Planejá
Comment=Organize a semana com atividades fixas e sugestões automáticas
Exec=$BIN
Icon=$APP_ID
Terminal=false
Categories=Office;Calendar;
Keywords=planeja;planejar;planner;planer;agenda;rotina;tarefas;semana;
StartupNotify=true
EOF

update-desktop-database "$HOME/.local/share/applications" 2>/dev/null || true
gtk-update-icon-cache -q "$HOME/.local/share/icons/hicolor" 2>/dev/null || true

echo "Planejá instalado. Procure por \"Planejá\" no menu de aplicativos."
echo "Também dá para abrir pelo terminal com: planeja"
