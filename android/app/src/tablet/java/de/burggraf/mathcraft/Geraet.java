package de.burggraf.mathcraft;

import com.getcapacitor.Plugin;

/** Tablet-Fassung: Schrifterkennung für den Stift. */
final class Geraet {
    private Geraet() {}

    static void anmelden(Anmelder a) { a.plugin(StiftPlugin.class); }

    interface Anmelder { void plugin(Class<? extends Plugin> klasse); }
}
