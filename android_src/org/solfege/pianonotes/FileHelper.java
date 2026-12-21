package org.solfege.pianonotes;

import android.content.Context;
import android.database.Cursor;
import android.net.Uri;
import android.provider.OpenableColumns;

import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;

/**
 * Copies entre les documents choisis par l'utilisateur (Storage Access
 * Framework, URI content://) et les fichiers de l'application.
 * Fait en Java : copier un flux octet par octet via pyjnius serait très lent.
 */
public class FileHelper {

    public static void copyUriToFile(Context context, Uri uri, String path) throws IOException {
        InputStream in = context.getContentResolver().openInputStream(uri);
        if (in == null) {
            throw new IOException("Document illisible");
        }
        try {
            OutputStream out = new FileOutputStream(path);
            try {
                copy(in, out);
            } finally {
                out.close();
            }
        } finally {
            in.close();
        }
    }

    public static void copyFileToUri(Context context, String path, Uri uri) throws IOException {
        OutputStream out = context.getContentResolver().openOutputStream(uri, "wt");
        if (out == null) {
            throw new IOException("Document impossible à écrire");
        }
        try {
            InputStream in = new FileInputStream(path);
            try {
                copy(in, out);
            } finally {
                in.close();
            }
        } finally {
            out.close();
        }
    }

    /** Nom affiché du document (ex. « Sonate.pdf »), ou null. */
    public static String displayName(Context context, Uri uri) {
        Cursor cursor = null;
        try {
            cursor = context.getContentResolver().query(
                    uri, new String[]{OpenableColumns.DISPLAY_NAME}, null, null, null);
            if (cursor != null && cursor.moveToFirst()) {
                return cursor.getString(0);
            }
        } catch (Exception e) {
            // nom facultatif
        } finally {
            if (cursor != null) {
                cursor.close();
            }
        }
        return null;
    }

    private static void copy(InputStream in, OutputStream out) throws IOException {
        byte[] buffer = new byte[65536];
        int n;
        while ((n = in.read(buffer)) > 0) {
            out.write(buffer, 0, n);
        }
    }
}
