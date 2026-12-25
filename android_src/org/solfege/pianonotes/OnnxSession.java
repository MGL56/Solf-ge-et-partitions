package org.solfege.pianonotes;

import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashSet;
import java.util.Map;
import java.util.Set;

import ai.onnxruntime.OnnxJavaType;
import ai.onnxruntime.OnnxTensor;
import ai.onnxruntime.OrtEnvironment;
import ai.onnxruntime.OrtException;
import ai.onnxruntime.OrtSession;
import ai.onnxruntime.TensorInfo;

/**
 * Un modèle ONNX, vu de Python (solfege/platform/onnx_android.py). Les tableaux
 * passent en octets ; une sortie peut aussi servir d'entrée au calcul suivant
 * sans repasser par Python ({@link #reuse}), ce qui rend le décodage rapide.
 */
public class OnnxSession {

    private final OrtEnvironment env = OrtEnvironment.getEnvironment();
    private final OrtSession session;
    private final Map<String, OnnxTensor> inputs = new HashMap<>();
    private final Set<String> borrowed = new HashSet<>(); // entrées appartenant à result
    private OrtSession.Result result;

    public OnnxSession(String path, int threads) throws OrtException {
        try (OrtSession.SessionOptions options = new OrtSession.SessionOptions()) {
            options.setIntraOpNumThreads(threads);
            // Sans réserve de mémoire : plus lent de quelques pour cent, mais Android
            // ferme les applis trop gourmandes.
            options.setCPUArenaAllocator(false);
            options.setMemoryPatternOptimization(false);
            session = env.createSession(path, options);
        }
    }

    public String[] inputNames() {
        return session.getInputNames().toArray(new String[0]);
    }

    public String[] outputNames() {
        return session.getOutputNames().toArray(new String[0]);
    }

    /** Entrée donnée en octets (petit-boutiste). type : FLOAT, INT64, BOOL... */
    public void input(String name, byte[] data, String shape, String type) throws OrtException {
        ByteBuffer buffer = ByteBuffer.allocateDirect(data.length).order(ByteOrder.nativeOrder());
        buffer.put(data);
        buffer.rewind();
        replace(name, OnnxTensor.createTensor(env, buffer, parse(shape), OnnxJavaType.valueOf(type)));
    }

    /**
     * La sortie du dernier calcul devient une entrée du suivant, sans copie. Elle est
     * libérée après ce calcul : l'entrée est à redonner chaque fois.
     */
    public void reuse(String input, String output) throws OrtException {
        replace(input, tensor(output));
        borrowed.add(input);
    }

    /** Calcule les sorties voulues, noms séparés par des virgules. */
    public void run(String outputs) throws OrtException {
        Set<String> wanted = new LinkedHashSet<>();
        for (String name : outputs.split(",")) {
            wanted.add(name);
        }
        OrtSession.Result previous = result;
        result = session.run(inputs, wanted);
        if (previous != null) {
            previous.close();
        }
    }

    public byte[] output(String name) throws OrtException {
        ByteBuffer buffer = tensor(name).getByteBuffer();
        byte[] data = new byte[buffer.remaining()];
        buffer.get(data);
        return data;
    }

    /** « type;dimension,dimension... » d'une sortie. */
    public String describe(String name) throws OrtException {
        TensorInfo info = tensor(name).getInfo();
        StringBuilder out = new StringBuilder(info.type.name()).append(';');
        long[] shape = info.getShape();
        for (int i = 0; i < shape.length; i++) {
            out.append(i > 0 ? "," : "").append(shape[i]);
        }
        return out.toString();
    }

    public void close() throws OrtException {
        for (Map.Entry<String, OnnxTensor> input : inputs.entrySet()) {
            if (!borrowed.contains(input.getKey())) {
                input.getValue().close();
            }
        }
        inputs.clear();
        borrowed.clear();
        if (result != null) {
            result.close();
            result = null;
        }
        session.close();
    }

    private OnnxTensor tensor(String name) throws OrtException {
        return (OnnxTensor) result.get(name).get();
    }

    private void replace(String name, OnnxTensor tensor) {
        OnnxTensor previous = inputs.put(name, tensor);
        if (!borrowed.remove(name) && previous != null) {
            previous.close();
        }
    }

    private static long[] parse(String shape) {
        if (shape.isEmpty()) {
            return new long[0];
        }
        String[] parts = shape.split(",");
        long[] out = new long[parts.length];
        for (int i = 0; i < parts.length; i++) {
            out[i] = Long.parseLong(parts[i]);
        }
        return out;
    }
}
