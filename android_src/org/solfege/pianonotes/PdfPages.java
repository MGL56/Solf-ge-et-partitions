package org.solfege.pianonotes;

import android.graphics.Bitmap;
import android.graphics.Color;
import android.graphics.pdf.PdfRenderer;
import android.os.ParcelFileDescriptor;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;

/** Pages d'un PDF enregistrées en images, pour que l'appli les lise comme des photos. */
public class PdfPages {

    /** Écrit 01.png, 02.png... dans folder ; renvoie le nombre de pages du PDF. */
    public static int render(String pdf, String folder, int width, int maxPages) throws IOException {
        try (ParcelFileDescriptor file = ParcelFileDescriptor.open(new File(pdf),
                ParcelFileDescriptor.MODE_READ_ONLY);
             PdfRenderer renderer = new PdfRenderer(file)) {
            int count = renderer.getPageCount();
            for (int i = 0; i < Math.min(count, maxPages); i++) {
                try (PdfRenderer.Page page = renderer.openPage(i)) {
                    int height = Math.max(1, Math.round((float) width * page.getHeight() / page.getWidth()));
                    Bitmap bitmap = Bitmap.createBitmap(width, height, Bitmap.Config.ARGB_8888);
                    bitmap.eraseColor(Color.WHITE);  // un PDF n'a pas de fond
                    page.render(bitmap, null, null, PdfRenderer.Page.RENDER_MODE_FOR_PRINT);
                    File target = new File(folder, String.format(java.util.Locale.ROOT, "%02d.png", i + 1));
                    try (FileOutputStream out = new FileOutputStream(target)) {
                        bitmap.compress(Bitmap.CompressFormat.PNG, 100, out);
                    } finally {
                        bitmap.recycle();
                    }
                }
            }
            return count;
        }
    }
}
