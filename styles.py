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
    font-family: "Segoe UI", "Ubuntu", sans-serif;
    font-size: 13px;
}

/* --- Panel Superior (Preferencias) --- */
/* Tono: Azul Índigo (Más claro/brillante) */
QFrame#MainPanel {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                                stop:0 #1a3a6e,
                                stop:1 #102a4c);
    border-radius: 15px;
    border: 1px solid #3c6efd;
}

/* --- Zona de Descargas (Lista) --- */
/* Tono: Azul Zafiro/Océano (Más oscuro y profundo que el panel) */
QWidget#ListContainer {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                                stop:0 #0c1e36,
                                stop:1 #081422);
    border-radius: 12px;
    border: 1px solid #1e3a5f; /* Borde sutil para delimitar */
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
    color: #5fa8ff; /* Azul brillante suave */
}
QLabel#DescApp {
    font-size: 12px;
    color: #b0c4de; /* Azul acero claro */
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

/* Entradas y Combos */
QLineEdit, QComboBox {
    background-color: #0d1829;
    color: #FFFFFF;
    border: 1px solid #2a3f5f;
    border-radius: 6px;
    padding: 8px;
}
QLineEdit:focus, QComboBox:hover {
    border: 1px solid #5fa8ff;
}
QComboBox::drop-down {
    border: none;
    width: 20px;
}
QComboBox QAbstractItemView {
    background-color: #102035;
    color: white;
    selection-background-color: #3c6efd;
    border: 1px solid #2a3f5f;
}

/* Botones Principales */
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

/* Botones de Acción */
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
    background-color: transparent; /* Importante para ver el degradado de abajo */
}
QScrollBar:vertical {
    background: rgba(15, 30, 60, 0.2); /* Casi transparente */
    width: 12px;
    border-radius: 6px;
    margin: 2px;
}
QScrollBar::handle:vertical {
    background: #2a3f5f;
    min-height: 20px;
    border-radius: 6px;
}

/* Tabs (Pestañas) */
QTabWidget::pane {
    border: none;
    background-color: transparent;
}
QTabBar::tab {
    background-color: #0f1e3c;
    color: #8899a6;
    padding: 10px 25px;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
    margin-right: 2px;
    font-weight: bold;
}
QTabBar::tab:selected {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                                stop:0 #2a3f5f,
                                stop:1 #1a2d4a);
    color: white;
    border-bottom: 2px solid #3c6efd;
}
/* --- Estilos para la Pestaña de Registro (Logs) --- */

/* La caja de texto de la consola */
QTextEdit {
    background-color: #050a14; /* Un azul casi negro más profundo */
    color: #00ff00;            /* Verde Matrix clásico para logs */
    font-family: 'Consolas', 'Monospace', monospace;
    font-size: 12px;
    border: 1px solid #1e3a5f;
    border-radius: 10px;
    padding: 10px;
}

/* Botón de Actualizar Registro */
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

/* Botón de Limpiar (Peligro/Borrar) */
QPushButton#LogClearBtn {
    background-color: #3d1a1a; /* Rojo oscuro muy sutil */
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
