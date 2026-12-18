# QML Implementation Mode

Use for QCNN, VQC, QNN, quantum kernel, QGAN, QLSTM, or hybrid quantum-classical code.

Required implementation pieces:

- data manifest and split loader;
- circuit or feature-map module;
- backend adapter for exact simulator, finite-shot simulator, noise model, and hardware when authorized;
- classical baseline on the same split;
- metrics and uncertainty script;
- figure/table generation script;
- focused tests.

Required reporting:

- qubits;
- depth;
- gates;
- shots;
- trainable parameters;
- optimizer;
- seed policy;
- backend;
- runtime;
- output schema.

Keep synthetic, subset, and smoke results clearly labeled.
