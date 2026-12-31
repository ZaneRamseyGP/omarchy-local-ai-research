// Offscreen local vision test. The only allowed action is clicking the pending
// control owned by this process. No desktop API or input device is opened.
#include <QtWidgets/QApplication>
#include <QtWidgets/QLabel>
#include <QtWidgets/QPushButton>
#include <QtWidgets/QVBoxLayout>
#include <QtTest/QTest>
#include <QtCore/QBuffer>
#include <QtCore/QRandomGenerator>
#include <QtCore/QTextStream>

int main(int argc, char **argv) {
  QApplication app(argc, argv);
  QWidget window;
  QVBoxLayout layout(&window);
  QLabel title("LOCAL TEST");
  QLabel state;
  QPushButton next;
  layout.setContentsMargins(25, 20, 25, 20);
  layout.setSpacing(12);
  layout.addWidget(&title);
  layout.addWidget(&state);
  layout.addWidget(&next);
  window.resize(540, 270);
  window.setStyleSheet(
    "QWidget { background:#f6f7fa; color:#153345; font: bold 26px 'DejaVu Sans'; }"
    "QLabel { qproperty-alignment: AlignCenter; }"
    "QPushButton { background:#2360b5; color:white; padding:14px; border-radius:9px; }"
    "QPushButton:disabled {background:#10704c; }");
  int generation = 0, clicks = 0;
  QString code;
  const auto reset = [&]() {
    ++generation;
    code = QString::number(QRandomGenerator::global()->bounded(1000,10000));
    state.setText("WAITING");
    next.setEnabled(true);
    next.setText("APPLY " + code);
  };
  reset();
  QObject::connect(&next,&QPushButton::clicked,[&]() {
    ++clicks;
    ++generation;
    state.setText("APPLIED " + code);
    next.setText("DONE");
    next.setEnabled(false);
  });
  window.show();
  QTextStream input(stdin), output(stdout);
  while (true) {
    app.processEvents();
    const auto line = input.readLine();
    if (line.isNull() || line == "quit") break;
    if (line == "capture") {
      QByteArray bytes;
      QBuffer buffer(&bytes);
      buffer.open(QIODevice::WriteOnly);
      if (!window.grab().save(&buffer,"PNG")) return 1;
      output << generation << ' ' << bytes.toBase64() << Qt::endl;
    } else if (line == "replace") {
      reset();
      output << "changed" << Qt::endl;
    } else if (line == "approve " + QString::number(generation) + " " + code && next.isEnabled()) {
      QTest::mouseClick(&next,Qt::LeftButton);
      output << "accepted " << clicks << Qt::endl;
    } else {
      output << "rejected " << clicks << Qt::endl;
    }
  }
}
