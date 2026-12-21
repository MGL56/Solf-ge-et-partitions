package org.solfege.pianonotes;

import android.app.Activity;
import android.content.Intent;
import android.content.IntentSender;

import com.google.android.gms.tasks.OnFailureListener;
import com.google.android.gms.tasks.OnSuccessListener;
import com.google.mlkit.vision.documentscanner.GmsDocumentScanner;
import com.google.mlkit.vision.documentscanner.GmsDocumentScannerOptions;
import com.google.mlkit.vision.documentscanner.GmsDocumentScanning;
import com.google.mlkit.vision.documentscanner.GmsDocumentScanningResult;

import java.util.List;

/**
 * Scanner de documents de Google (ML Kit, services Google Play) : détection
 * des bords de la page, correction de perspective, plusieurs pages.
 * Le résultat revient dans onActivityResult avec le code de requête donné ;
 * les pages se lisent avec {@link #pageUris(Intent)}. Si le scanner ne peut
 * pas démarrer (pas de services Google Play…), {@link #lastError()} le dit.
 */
public class ScanHelper {

    private static volatile String lastError = null;
    private static volatile boolean started = false;

    public static String lastError() {
        return lastError;
    }

    public static boolean started() {
        return started;
    }

    public static void start(final Activity activity, final int requestCode, int pageLimit) {
        lastError = null;
        started = false;
        try {
            GmsDocumentScannerOptions options = new GmsDocumentScannerOptions.Builder()
                    .setGalleryImportAllowed(true)
                    .setPageLimit(pageLimit)
                    .setResultFormats(GmsDocumentScannerOptions.RESULT_FORMAT_JPEG)
                    .setScannerMode(GmsDocumentScannerOptions.SCANNER_MODE_FULL)
                    .build();
            GmsDocumentScanner scanner = GmsDocumentScanning.getClient(options);
            scanner.getStartScanIntent(activity)
                    .addOnSuccessListener(new OnSuccessListener<IntentSender>() {
                        @Override
                        public void onSuccess(IntentSender sender) {
                            try {
                                activity.startIntentSenderForResult(sender, requestCode, null, 0, 0, 0);
                                started = true;
                            } catch (IntentSender.SendIntentException e) {
                                lastError = String.valueOf(e.getMessage());
                            }
                        }
                    })
                    .addOnFailureListener(new OnFailureListener() {
                        @Override
                        public void onFailure(Exception e) {
                            lastError = String.valueOf(e.getMessage());
                        }
                    });
        } catch (Throwable e) {
            lastError = String.valueOf(e.getMessage());
        }
    }

    /** URI des images des pages scannées, dans l'ordre. */
    public static String[] pageUris(Intent data) {
        GmsDocumentScanningResult result = GmsDocumentScanningResult.fromActivityResultIntent(data);
        if (result == null || result.getPages() == null) {
            return new String[0];
        }
        List<GmsDocumentScanningResult.Page> pages = result.getPages();
        String[] out = new String[pages.size()];
        for (int i = 0; i < pages.size(); i++) {
            out[i] = pages.get(i).getImageUri().toString();
        }
        return out;
    }
}
