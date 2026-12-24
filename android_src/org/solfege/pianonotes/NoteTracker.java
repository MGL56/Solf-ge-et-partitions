package org.solfege.pianonotes;

/**
 * Transforme une suite de trames (niveau, note détectée) en notes jouées.
 *
 * Une note n'est retenue que si la même hauteur est détectée sur deux trames de suite.
 * Une note tenue ne compte qu'une fois ; elle compte de nouveau si elle est rejouée
 * (nouvelle attaque : le niveau remonte nettement) ou après un silence.
 * Sans dépendance à Android (testable sur ordinateur).
 */
public final class NoteTracker {

    private final double silence;
    private int lastNote = -1;
    private int candidate = -1;
    private int count = 0;
    private double previous = 0;
    private boolean armed = true;
    private boolean quiet = true;

    public NoteTracker(double silence) {
        this.silence = silence;
    }

    /** Renvoie le numéro MIDI d'une note qui vient d'être jouée, ou -1. */
    public int feed(double level, int midi) {
        if (level < silence) {
            lastNote = -1;
            candidate = -1;
            count = 0;
            previous = level;
            armed = true;
            quiet = true;
            return -1;
        }
        if (quiet && level < silence * 2) {
            previous = level;
            return -1;  // son qui s'éteint en oscillant autour du seuil : pas une attaque
        }
        quiet = false;
        if (level > previous * 1.6 && level > silence * 2) {
            armed = true;  // nouvelle attaque
        }
        previous = level;
        if (midi < 0) {
            return -1;
        }
        if (midi == candidate) {
            count++;
        } else {
            candidate = midi;
            count = 1;
        }
        if (count >= 2 && (midi != lastNote || armed)) {
            lastNote = midi;
            armed = false;
            return midi;
        }
        return -1;
    }
}
