import QtQuick 2.0;
import calamares.slideshow 1.0;

Presentation {
    id: presentation
    Timer { interval: 6000; running: true; repeat: true; onTriggered: presentation.goToNextSlide() }

    Slide {
        Rectangle { anchors.fill: parent; color: "#12345a" }
        Text { anchors.centerIn: parent; horizontalAlignment: Text.AlignHCenter; color: "white"; font.pixelSize: 26
               text: "Ласкаво просимо до MiniWin 7\nШвидка система з підтримкою Windows-програм (Wine)" }
    }
    Slide {
        Rectangle { anchors.fill: parent; color: "#0879bd" }
        Text { anchors.centerIn: parent; horizontalAlignment: Text.AlignHCenter; color: "white"; font.pixelSize: 26
               text: "Драйвери Wi-Fi, графіки, звуку та принтерів\nвстановлюються автоматично" }
    }
    Slide {
        Rectangle { anchors.fill: parent; color: "#061638" }
        Text { anchors.centerIn: parent; horizontalAlignment: Text.AlignHCenter; color: "white"; font.pixelSize: 24
               text: "Автор: Мартинів Д.\nDMM_Studio Pro · Україна, Львів · 2026" }
    }
}
