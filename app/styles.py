APP_STYLESHEET = """
* {
    font-family: "Segoe UI", "Inter", sans-serif;
    font-size: 13px;
}
QMainWindow, QWidget {
    background-color: #07101b;
    color: #dce9f5;
}
QFrame#sidebar, QFrame#topbar, QFrame#panel, QGroupBox {
    background-color: #0b1826;
    border: 1px solid #17334b;
    border-radius: 10px;
}
QFrame#topbar {
    border-radius: 0px;
    border-left: none;
    border-right: none;
    border-top: none;
}
QLabel#title {
    color: #ffffff;
    font-size: 24px;
    font-weight: 700;
}
QLabel#subtitle {
    color: #84a6bf;
    font-size: 12px;
}
QLabel#sectionTitle {
    color: #48c9ff;
    font-size: 13px;
    font-weight: 700;
}
QLabel#metricValue {
    color: #ffffff;
    font-size: 25px;
    font-weight: 700;
}
QLabel#metricCaption {
    color: #7d9bb1;
    font-size: 11px;
}
QLabel#videoCanvas {
    background-color: #03070c;
    border: 1px solid #21415b;
    border-radius: 10px;
    color: #587286;
    font-size: 16px;
}
QPushButton {
    min-height: 34px;
    padding: 4px 13px;
    background-color: #10243a;
    border: 1px solid #285273;
    border-radius: 7px;
    color: #dce9f5;
}
QPushButton:hover {
    background-color: #15324f;
    border-color: #42bff3;
}
QPushButton:pressed {
    background-color: #0d1d2e;
}
QPushButton#primary {
    background-color: #075f98;
    border-color: #169ae8;
    font-weight: 600;
}
QPushButton#danger {
    background-color: #451822;
    border-color: #b23349;
}
QPushButton#nav {
    text-align: left;
    min-height: 40px;
    border: none;
    background-color: transparent;
}
QPushButton#nav:hover {
    background-color: #102b44;
}
QComboBox, QDoubleSpinBox, QSpinBox, QLineEdit {
    min-height: 32px;
    padding: 2px 8px;
    background-color: #081521;
    border: 1px solid #24425a;
    border-radius: 6px;
    color: #dce9f5;
}
QComboBox QAbstractItemView {
    background-color: #0b1826;
    selection-background-color: #145b89;
}
QTableWidget {
    background-color: #081521;
    alternate-background-color: #0b1a28;
    border: 1px solid #1a3448;
    border-radius: 7px;
    gridline-color: #17334b;
    selection-background-color: #145b89;
}
QHeaderView::section {
    background-color: #102236;
    color: #9db8cb;
    border: none;
    border-right: 1px solid #1b3a51;
    padding: 6px;
}
QProgressBar {
    background-color: #081521;
    border: 1px solid #1d3c53;
    border-radius: 5px;
    text-align: center;
    color: #cfe1ef;
}
QProgressBar::chunk {
    background-color: #168fd0;
    border-radius: 4px;
}
QSlider::groove:horizontal {
    height: 5px;
    background: #17334b;
}
QSlider::handle:horizontal {
    width: 15px;
    margin: -5px 0;
    border-radius: 7px;
    background: #42c5ff;
}
QStatusBar {
    background-color: #07101b;
    color: #8ba8bb;
}
"""
