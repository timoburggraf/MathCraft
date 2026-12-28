package de.burggraf.mathcraft;

import com.getcapacitor.BridgeActivity;
import android.os.Bundle;

public class MainActivity extends BridgeActivity {
    @Override
    public void onCreate(Bundle savedInstanceState) {
        registerPlugin(MathCraftCredentialsPlugin.class);
        // Was nur eine Variante hat (Tablet: Schrifterkennung), meldet src/<geraet>/java/…/Geraet an.
        Geraet.anmelden(this::registerPlugin);
        super.onCreate(savedInstanceState);
    }
}
