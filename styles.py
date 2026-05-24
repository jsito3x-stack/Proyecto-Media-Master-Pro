# styles.py

STYLESHEET = """
/* --- Tema Azul Profundo Profesional (Capas de Azul) --- */
QMainWindow {
    /* Fondo Base: Azul Medianoche */
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                                stop:0 #020b1a,
                                stop:0.5 #09142a,
                                stop:1 #0f1e3c);
}

QWidget {
    color: #E0E0E0;
    font-family: "Segoe UI Variable Text", "Segoe UI", "Ubuntu", sans-serif;
    font-size: 14px;
}

/* --- Panel Superior (Preferencias) --- */
/* Tono: Azul Indico (Mas claro/brillante) */
QFrame#MainPanel {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                                stop:0 #1a3a6e,
                                stop:1 #102a4c);
    border-radius: 15px;
    border: 1px solid #3c6efd;
}

/* --- Zona de Descargas (Lista) --- */
/* Tono: Azul Zafiro/Oceano (Mas oscuro y profundo que el panel) */
QWidget#ListContainer {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                                stop:0 #0c1e36,
                                stop:1 #081422);
    border-radius: 12px;
    border: 1px solid #1e3a5f;
}

/* Tarjetas de Video */
/* Tono: Azul Pizarra (Intermedio) */
QFrame#VideoCard {
    background-color: #152238;
    border-radius: 10px;
    border: 1px solid #2a3f5f;
}

/* Textos */
QLabel {
    color: #FFFFFF;
}
QLabel#TitleApp {
    font-size: 28px;
    font-weight: bold;
    color: #5fa8ff;
}
QLabel#DescApp {
    font-size: 12px;
    color: #b0c4de;
    margin-bottom: 10px;
}
QLabel#MetaLabel {
    color: #8899a6;
    font-size: 11px;
}
QLabel#StatusLabel {
    color: #00d2d3;
    font-size: 12px;
    font-weight: bold;
}
QLabel#LogTitle {
    font-size: 18px;
    font-weight: bold;
    color: #5fa8ff;
    margin-bottom: 10px;
}
QLabel#FiltersTitle {
    font-size: 18px;
    font-weight: bold;
    color: #5fa8ff;
    font-family: "Segoe UI Variable Text", "Segoe UI", "Ubuntu", sans-serif;
}

/* Entradas y Combos */
QLineEdit, QComboBox {
    background-color: #0d1829;
    color: #FFFFFF;
    border: 1px solid #2a3f5f;
    border-radius: 6px;
    padding: 8px;
    font-size: 14px;
}
QLineEdit:focus, QComboBox:hover {
    border: 1px solid #5fa8ff;
}
QLineEdit {
    selection-background-color: #3c6efd;
    selection-color: #ffffff;
}
QComboBox::drop-down {
    border: none;
    width: 20px;
}
QComboBox QAbstractItemView {
    background-color: #102035;
    color: white;
    selection-background-color: #3c6efd;
    selection-color: #ffffff;
    border: 1px solid #2a3f5f;
}

QFrame#FiltersPanel QCheckBox {
    color: #f4f8ff;
    spacing: 6px;
}

QFrame#FiltersPanel QCheckBox::indicator {
    width: 14px;
    height: 14px;
    border: 1px solid #7ea4d6;
    background-color: #0b1728;
}

QFrame#FiltersPanel QCheckBox::indicator:checked {
    background-color: #4a8cff;
    border: 1px solid #9ec0ff;
}

QFrame#FiltersPanel QComboBox {
    min-width: 90px;
    min-height: 20px;
    color: #ffffff;
    background-color: #0b1b31;
    border: 1px solid #3d6191;
    padding-top: 3px;
    padding-bottom: 3px;
}

QFrame#FiltersPanel QComboBox::drop-down {
    width: 22px;
    border-left: 1px solid #3d6191;
}

QFrame#FiltersPanel QComboBox QAbstractItemView {
    background-color: #102035;
    color: #f4f8ff;
    selection-background-color: #3c6efd;
}

QFrame#TimelinePanel {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                                stop:0 #0c1a30,
                                stop:1 #10233f);
    border: 1px solid #2a4a78;
    border-radius: 10px;
}

QFrame#TimelinePanel QSlider::groove:horizontal {
    border: 1px solid #2f4f7f;
    height: 8px;
    background: #0a1424;
    border-radius: 4px;
}

QFrame#TimelinePanel QSlider::sub-page:horizontal {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                                stop:0 #2f7bff,
                                stop:1 #00b9d8);
    border-radius: 4px;
}

QFrame#TimelinePanel QSlider::add-page:horizontal {
    background: #203754;
    border-radius: 4px;
}

QFrame#TimelinePanel QSlider::handle:horizontal {
    background: #e8f2ff;
    border: 1px solid #5a8ecc;
    width: 14px;
    margin: -5px 0;
    border-radius: 7px;
}

QAbstractItemView {
    background-color: #102035;
    color: #f4f8ff;
    border: 1px solid #2a3f5f;
    selection-background-color: #3c6efd;
    selection-color: #ffffff;
    alternate-background-color: #122844;
}

QMenu {
    background-color: #102035;
    color: #f4f8ff;
    border: 1px solid #2a3f5f;
    padding: 6px;
}
QMenu::item {
    background-color: transparent;
    color: #f4f8ff;
    padding: 8px 24px 8px 12px;
    border-radius: 6px;
}
QMenu::item:selected {
    background-color: #3c6efd;
    color: #ffffff;
}
QMenu::item:disabled {
    color: #6f86a6;
}
QMenu::separator {
    height: 1px;
    background: #2a3f5f;
    margin: 6px 8px;
}

QToolTip {
    background-color: #102035;
    color: #f4f8ff;
    border: 1px solid #3c6efd;
    padding: 6px 8px;
}

/* Botones Principales */
QPushButton {
    background-color: #183357;
    color: #ecf4ff;
    border: 1px solid #2f5380;
    border-radius: 8px;
    padding: 9px 14px;
    font-weight: 600;
}
QPushButton:hover {
    background-color: #234473;
    border-color: #4f7ec0;
}

QPushButton#MainBtn {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                                stop:0 #3c6efd,
                                stop:1 #2850a8);
    color: white;
    border-radius: 8px;
    padding: 10px;
    font-weight: bold;
    border: none;
}
QPushButton#MainBtn:hover {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                                stop:0 #5a8bff,
                                stop:1 #3c6efd);
}

QPushButton#AddBtn {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                                stop:0 #00b894,
                                stop:1 #00a884);
    color: white;
    border-radius: 8px;
    padding: 10px;
    font-weight: bold;
}
QPushButton#AddBtn:hover {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                                stop:0 #00d9a6,
                                stop:1 #00b894);
}

/* Botones de Accion */
QPushButton#ActionBtn {
    background: transparent;
    color: #8899a6;
    border: none;
    font-size: 18px;
}
QPushButton#ActionBtn:hover {
    color: #5fa8ff;
}

/* Barra de Progreso */
QProgressBar {
    border: none;
    border-radius: 5px;
    background-color: #0d1829;
    height: 8px;
    text-align: center;
}
QProgressBar::chunk {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                                stop:0 #3c6efd,
                                stop:1 #00d2d3);
    border-radius: 5px;
}

/* Scroll */
QScrollArea {
    border: none;
    background-color: transparent;
}
QScrollBar:vertical {
    background: rgba(15, 30, 60, 0.2);
    width: 12px;
    border-radius: 6px;
    margin: 2px;
}
QScrollBar::handle:vertical {
    background: #2a3f5f;
    min-height: 20px;
    border-radius: 6px;
}

/* Tabs (Pestanas) */
QTabWidget::pane {
    border: none;
    background-color: transparent;
}
QTabBar::tab {
    background-color: #0f1e3c;
    color: #a7bdd9;
    padding: 12px 28px;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
    margin-right: 2px;
    font-weight: bold;
    font-size: 14px;
}
QTabBar::tab:selected {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                                stop:0 #2a3f5f,
                                stop:1 #1a2d4a);
    color: white;
    border-bottom: 3px solid #5fa8ff;
}

/* Dialogos y ventanas modales */
QDialog {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                                stop:0 #102a4c,
                                stop:1 #0b1c33);
    color: #e7eefc;
}
QMessageBox {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                                stop:0 #102a4c,
                                stop:1 #0b1c33);
    color: #e7eefc;
}
QMessageBox QLabel {
    color: #f4f8ff;
    background: transparent;
    min-width: 320px;
    font-size: 13px;
}
QMessageBox QPlainTextEdit,
QMessageBox QTextEdit,
QMessageBox QLineEdit,
QDialog QPlainTextEdit,
QDialog QTextEdit,
QDialog QLineEdit {
    background-color: #0d1829;
    color: #ffffff;
    border: 1px solid #2a3f5f;
    selection-background-color: #3c6efd;
    selection-color: #ffffff;
}
QMessageBox QPushButton {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                                stop:0 #3c6efd,
                                stop:1 #2850a8);
    color: white;
    border-radius: 8px;
    padding: 8px 16px;
    min-width: 96px;
    border: none;
    font-weight: bold;
}
QMessageBox QPushButton:hover {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                                stop:0 #5a8bff,
                                stop:1 #3c6efd);
}

/* Selector de archivos (solo aplica si NO es nativo) */
QFileDialog {
    background-color: #0f1e3c;
    color: #e7eefc;
}
QFileDialog QWidget {
    background-color: #0f1e3c;
    color: #e7eefc;
}
QFileDialog QLineEdit {
    background-color: #0d1829;
    color: #ffffff;
    border: 1px solid #2a3f5f;
    border-radius: 6px;
    padding: 6px 8px;
}
QFileDialog QListView,
QFileDialog QTreeView {
    background-color: #102035;
    color: #f4f8ff;
    border: 1px solid #2a3f5f;
    selection-background-color: #3c6efd;
    selection-color: #ffffff;
}
QFileDialog QComboBox {
    background-color: #0d1829;
    color: #ffffff;
    border: 1px solid #2a3f5f;
    border-radius: 6px;
    padding: 6px 8px;
}
QFileDialog QHeaderView::section {
    background-color: #132846;
    color: #dbe7ff;
    border: none;
    border-bottom: 1px solid #2a3f5f;
    padding: 6px 8px;
}
QFileDialog QMenu {
    background-color: #102035;
    color: #f4f8ff;
}
QFileDialog QPushButton {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                                stop:0 #3c6efd,
                                stop:1 #2850a8);
    color: white;
    border-radius: 8px;
    padding: 8px 14px;
    border: none;
    font-weight: bold;
}
QFileDialog QPushButton:hover {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                                stop:0 #5a8bff,
                                stop:1 #3c6efd);
}

/* Estilos para la pestana de registro */
QTextEdit {
    background-color: #050a14;
    color: #00ff00;
    font-family: 'Consolas', 'Monospace', monospace;
    font-size: 12px;
    border: 1px solid #1e3a5f;
    border-radius: 10px;
    padding: 10px;
    selection-background-color: #3c6efd;
    selection-color: #ffffff;
}
QTextEdit#LogConsole {
    background-color: #050a14;
    color: #00ff88;
    border: 2px solid #1e3a5f;
}
QPlainTextEdit {
    background-color: #050a14;
    color: #d9f6ff;
    border: 1px solid #1e3a5f;
    border-radius: 10px;
    padding: 10px;
    selection-background-color: #3c6efd;
    selection-color: #ffffff;
}
QPlainTextEdit#TranslatorLog {
    background-color: #0f2027;
    color: #9fe8ff;
    border: 1px solid #2a3f5f;
    border-radius: 8px;
    padding: 10px;
}

QPushButton#LogRefreshBtn {
    background-color: #1a3a6e;
    color: #5fa8ff;
    border: 1px solid #3c6efd;
    border-radius: 6px;
    padding: 8px 15px;
    font-weight: bold;
}
QPushButton#LogRefreshBtn:hover {
    background-color: #2a4a7e;
    color: white;
}

QPushButton#LogClearBtn {
    background-color: #3d1a1a;
    color: #ff7675;
    border: 1px solid #632a2a;
    border-radius: 6px;
    padding: 8px 15px;
    font-weight: bold;
}
QPushButton#LogClearBtn:hover {
    background-color: #5d2a2a;
    color: white;
}

"""
