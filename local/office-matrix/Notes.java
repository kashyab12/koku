import java.awt.event.ActionEvent;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import javax.swing.*;
import javax.swing.event.DocumentEvent;
import javax.swing.event.DocumentListener;

/** Standalone Swing control for comparison with jEdit's custom text area. */
public final class Notes {
    public static void main(String[] args) throws IOException {
        Path file = Path.of(args[0]);
        String text = Files.readString(file);
        SwingUtilities.invokeLater(() -> open(file, text));
    }

    private static void open(Path file, String text) {
        String title = file.getFileName() + " - Notes";
        JFrame frame = new JFrame(title);
        frame.setDefaultCloseOperation(JFrame.EXIT_ON_CLOSE);
        JTextArea area = new JTextArea(text, 12, 50);
        area.setCaretPosition(0);
        area.getDocument().addDocumentListener(new DocumentListener() {
            public void insertUpdate(DocumentEvent event) { frame.setTitle("*" + title); }
            public void removeUpdate(DocumentEvent event) { frame.setTitle("*" + title); }
            public void changedUpdate(DocumentEvent event) { frame.setTitle("*" + title); }
        });
        area.getInputMap().put(KeyStroke.getKeyStroke("control S"), "save");
        area.getActionMap().put("save", new AbstractAction() {
            public void actionPerformed(ActionEvent event) {
                try {
                    Files.writeString(file, area.getText());
                    frame.setTitle(title);
                } catch (IOException failure) {
                    JOptionPane.showMessageDialog(frame, failure.getMessage());
                }
            }
        });
        frame.add(new JScrollPane(area));
        frame.pack();
        frame.setLocationByPlatform(true);
        frame.setVisible(true);
    }
}
