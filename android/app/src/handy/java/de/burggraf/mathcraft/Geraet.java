package de.burggraf.mathcraft;

import com.getcapacitor.Plugin;

/** Handy-Fassung: keine zusätzlichen Erweiterungen. */
final class Geraet {
    private Geraet() {}

    static void anmelden(Anmelder a) {}

    interface Anmelder { void plugin(Class<? extends Plugin> klasse); }
}
