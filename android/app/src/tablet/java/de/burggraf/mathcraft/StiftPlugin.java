package de.burggraf.mathcraft;

import com.getcapacitor.JSArray;
import com.getcapacitor.JSObject;
import com.getcapacitor.Plugin;
import com.getcapacitor.PluginCall;
import com.getcapacitor.PluginMethod;
import com.getcapacitor.annotation.CapacitorPlugin;
import com.google.android.gms.tasks.Task;
import com.google.android.gms.tasks.Tasks;
import com.google.mlkit.common.model.DownloadConditions;
import com.google.mlkit.common.model.RemoteModelManager;
import com.google.mlkit.vision.digitalink.common.RecognitionCandidate;
import com.google.mlkit.vision.digitalink.common.RecognitionResult;
import com.google.mlkit.vision.digitalink.recognition.DigitalInkRecognition;
import com.google.mlkit.vision.digitalink.recognition.DigitalInkRecognitionModel;
import com.google.mlkit.vision.digitalink.recognition.DigitalInkRecognitionModelIdentifier;
import com.google.mlkit.vision.digitalink.recognition.DigitalInkRecognizer;
import com.google.mlkit.vision.digitalink.recognition.DigitalInkRecognizerOptions;
import com.google.mlkit.vision.digitalink.recognition.Ink;
import com.google.mlkit.vision.digitalink.recognition.RecognitionContext;
import com.google.mlkit.vision.digitalink.recognition.WritingArea;

import org.json.JSONArray;
import org.json.JSONException;

import java.util.ArrayList;
import java.util.List;

/**
 * Handschrift lesen (Google ML Kit, auf dem Gerät — Striche und Text verlassen es nicht).
 *
 * Gelesen wird mit zwei Sprachmodellen, Deutsch und Englisch. Zurück kommen die
 * Kandidaten beider Modelle; das Urteil darüber fällt die Web-Seite.
 */
@CapacitorPlugin(name = "Stift")
public class StiftPlugin extends Plugin {
    private static final String[] SPRACHEN = {"de", "en-US"};
    private final DigitalInkRecognizer[] leser = new DigitalInkRecognizer[SPRACHEN.length];

    private DigitalInkRecognitionModel modell(String sprache) throws Exception {
        DigitalInkRecognitionModelIdentifier id = DigitalInkRecognitionModelIdentifier.fromLanguageTag(sprache);
        if (id == null) throw new IllegalStateException("kein Modell für " + sprache);
        return DigitalInkRecognitionModel.builder(id).build();
    }

    /** Lädt die Modelle beim ersten Mal (je rund 20 MB), danach sofort fertig, auch offline. */
    @PluginMethod
    public void bereit(PluginCall call) {
        try {
            RemoteModelManager m = RemoteModelManager.getInstance();
            List<Task<Void>> laden = new ArrayList<>();
            for (String s : SPRACHEN) laden.add(m.download(modell(s), new DownloadConditions.Builder().build()));
            Tasks.whenAll(laden)
                .addOnSuccessListener(x -> {
                    try {
                        for (int i = 0; i < SPRACHEN.length; i++)
                            if (leser[i] == null)
                                leser[i] = DigitalInkRecognition.getClient(
                                    DigitalInkRecognizerOptions.builder(modell(SPRACHEN[i])).setMaxResultCount(5).build());
                        call.resolve(new JSObject().put("bereit", true));
                    } catch (Exception e) { call.reject(String.valueOf(e.getMessage())); }
                })
                .addOnFailureListener(e -> call.reject(String.valueOf(e.getMessage())));
        } catch (Exception e) { call.reject(String.valueOf(e.getMessage())); }
    }

    /** striche: [[[x,y,ms],…],…], breite/hoehe: Schreibfläche in denselben Einheiten,
     *  vortext (freiwillig): was vor dem Geschriebenen steht. */
    @PluginMethod
    public void lesen(PluginCall call) {
        if (leser[0] == null || leser[1] == null) { call.reject("nicht bereit"); return; }
        try {
            Ink.Builder tinte = Ink.builder();
            JSArray striche = call.getArray("striche");
            for (int i = 0; i < striche.length(); i++) {
                JSONArray punkte = striche.getJSONArray(i);
                Ink.Stroke.Builder strich = Ink.Stroke.builder();
                for (int k = 0; k < punkte.length(); k++) {
                    JSONArray p = punkte.getJSONArray(k);
                    strich.addPoint(Ink.Point.create((float) p.getDouble(0), (float) p.getDouble(1), p.getLong(2)));
                }
                tinte.addStroke(strich.build());
            }
            RecognitionContext rahmen = RecognitionContext.builder().setPreContext(call.getString("vortext", ""))
                .setWritingArea(new WritingArea(call.getFloat("breite", 800f), call.getFloat("hoehe", 300f))).build();
            Ink ink = tinte.build();
            Task<RecognitionResult> a = leser[0].recognize(ink, rahmen), b = leser[1].recognize(ink, rahmen);
            Tasks.whenAll(a, b)
                .addOnSuccessListener(x -> call.resolve(new JSObject()
                    .put("deutsch", texte(a.getResult())).put("englisch", texte(b.getResult()))))
                .addOnFailureListener(e -> call.reject(String.valueOf(e.getMessage())));
        } catch (JSONException | RuntimeException e) { call.reject(String.valueOf(e.getMessage())); }
    }

    private static JSArray texte(RecognitionResult r) {
        JSArray aus = new JSArray();
        for (RecognitionCandidate k : r.getCandidates()) aus.put(k.getText());
        return aus;
    }

    @Override
    protected void handleOnDestroy() {
        for (int i = 0; i < leser.length; i++) if (leser[i] != null) { leser[i].close(); leser[i] = null; }
    }
}
