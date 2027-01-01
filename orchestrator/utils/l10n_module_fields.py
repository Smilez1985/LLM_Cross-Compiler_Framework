#!/usr/bin/env python3
"""
The explanations of the module wizard's format fields: the English is the field's description in
schemas/target_template.py (a test compares them), which the command line and an AI read.
"""

TEXTS = {
    "en": {
        "module.field.id": "The format's id as builds name it, lower case, e.g. hef",
        "module.field.label": "The format as the person reads it, e.g. HEF (Hailo NPU)",
        "module.field.converter.command": (
            "'llama.cpp' (GGUF, built in), a program of the build image (absolute path or a plain name on its PATH), "
            "modules/NAME_module.sh or scripts/NAME.py of the target"),
        "module.field.converter.args": (
            "Arguments, one word each; placeholders: {input}, {output}, {output_dir}, {quant}, {model_name}, "
            "{work_dir}"),
        "module.field.input": "The model formats the converter takes: hf (a Hugging Face model), onnx, gguf",
        "module.field.output_extension": "The extension of the converted file, e.g. hef",
        "module.field.quantizations": "The quantization types the converter offers, e.g. int8 int16",
        "module.field.default_quantization": "The type a build takes when none is chosen (one of the types)",
        "module.field.runtime_libraries": "The libraries the board needs to run the format's models",
        "module.field.runtime_libraries.name": "File name, e.g. libvendorrt.so",
        "module.field.runtime_libraries.version": "Its version, e.g. 2.1.0",
        "module.field.runtime_libraries.image_path":
            "Where it is in the build image, e.g. /opt/vendor/lib/libvendorrt.so",
        "module.field.runtime_libraries.redistributable":
            "Whether the vendor's licence allows passing it on in a package (then it is copied into the package)",
        "module.field.runtime_libraries.source_url":
            "Where the person fetches it under their own licence acceptance (required when it may not be passed on)",
        "module.field.runtime_libraries.licence_url": "Where the vendor's licence of the library is",
        "module.field.board_paths.install_dir": "Where the package is installed on the board",
        "module.field.board_paths.model_dir": "Where the models go on the board",
        "module.field.board_paths.lib_dir": "Where the runtime libraries go on the board",
        "module.field.sdk.toolkit": "The vendor's toolkit that converts, e.g. HailoRT DFC",
        "module.field.sdk.version": "Its version, e.g. 3.27.0",
        "module.field.sdk.runtime_key": "The probe key of the board's runtime version, e.g. HAILO_RUNTIME_VERSION",
        "module.field.sdk.runtime_name": "The runtime's name as the person reads it, e.g. libhailort",
        "module.field.sdk.driver_key": "The probe key of the board's NPU driver version",
        "module.field.sdk.driver_min": "The driver's minimum version (below it the build stops)",
        "module.field.sdk.driver_recommended": "The driver's recommended version (below it a warning)",
        "module.field.sdk.also":
            "Further versions a build can choose, one per major version, each installed in the image",
        "module.field.sdk.also.version": "Its version, e.g. 2.9.1",
        "module.field.vendor_files":
            "Vendor files that may not be passed on: the person fetches them under their own licence acceptance",
        "module.field.vendor_files.name":
            "The file's name as the vendor publishes it, e.g. vendor_sdk-2.1.0-py3-none-linux_x86_64.whl",
        "module.field.vendor_files.url": (
            "The vendor's download page (where the person signs in and downloads it), or the file itself when "
            "`direct` is set"),
        "module.field.vendor_files.licence_url": "Where the vendor's licence of the file is",
        "module.field.vendor_files.purpose": "What the file is for, in a few words",
        "module.field.vendor_files.sha256": (
            "The file's sha256 when the vendor publishes it (then a file with another one is refused); empty: the "
            "person confirms the file's own"),
        "module.field.vendor_files.dest": (
            "Where the build image gets it, e.g. /opt/vendor/sdk.whl (a toolchain the build needs); empty: only for "
            "the board, the person installs it there"),
        "module.field.vendor_files.size": "The file's size in bytes when the vendor publishes it (needed with direct)",
        "module.field.vendor_files.executable": "The build image runs it (a compiler or converter program)",
        "module.field.vendor_files.direct": (
            "The address is the file itself on a public server without a sign-in: the framework may download it "
            "after the person accepted the licence"),
        "module.field.vendor_files.licence_file": (
            "The licence text in the target folder (licences/NAME.txt), when the licence allows shipping its text; "
            "empty: read from licence_url"),
        "module.field.notes": "A note the Builder shows with the format",
        "module.field.quantize_on": (
            "Where the converter quantizes on the building computer: cpu (in RAM, as llama.cpp, RKNN and RKLLM) or "
            "gpu (in graphics memory, as AWQ, GPTQ and EXL3)"),
        "module.field.gpu_memory": (
            "With gpu: the whole model in graphics memory (model) or calibrated layer by layer (layer, as AWQ, GPTQ "
            "and EXL3); empty with gpu means model"),
    },
    "de": {
        "module.field.id": "Die ID des Formats, wie Builds es nennen, in Kleinbuchstaben, z. B. hef",
        "module.field.label": "Das Format, wie du es liest, z. B. HEF (Hailo NPU)",
        "module.field.converter.command": (
            "'llama.cpp' (GGUF, eingebaut), ein Programm des Build-Images (absoluter Pfad oder ein einfacher Name in "
            "seinem PATH), modules/NAME_module.sh oder scripts/NAME.py des Targets"),
        "module.field.converter.args":
            "Argumente, je ein Wort; Platzhalter: {input}, {output}, {output_dir}, {quant}, {model_name}, {work_dir}",
        "module.field.input": "Die Modellformate, die der Konverter annimmt: hf (ein Hugging-Face-Modell), onnx, gguf",
        "module.field.output_extension": "Die Dateiendung der umgewandelten Datei, z. B. hef",
        "module.field.quantizations": "Die Quantisierungstypen, die der Konverter anbietet, z. B. int8 int16",
        "module.field.default_quantization": "Der Typ, den ein Build nimmt, wenn keiner gewählt ist (einer der Typen)",
        "module.field.runtime_libraries":
            "Die Bibliotheken, die das Board braucht, um die Modelle des Formats auszuführen",
        "module.field.runtime_libraries.name": "Dateiname, z. B. libvendorrt.so",
        "module.field.runtime_libraries.version": "Ihre Version, z. B. 2.1.0",
        "module.field.runtime_libraries.image_path":
            "Wo sie im Build-Image liegt, z. B. /opt/vendor/lib/libvendorrt.so",
        "module.field.runtime_libraries.redistributable": (
            "Ob die Lizenz des Herstellers erlaubt, sie in einem Paket weiterzugeben (dann wird sie ins Paket "
            "kopiert)"),
        "module.field.runtime_libraries.source_url": (
            "Wo du sie mit deiner eigenen Zustimmung zur Lizenz holst (nötig, wenn sie nicht weitergegeben werden "
            "darf)"),
        "module.field.runtime_libraries.licence_url": "Wo die Lizenz des Herstellers für die Bibliothek steht",
        "module.field.board_paths.install_dir": "Wo das Paket auf dem Board installiert wird",
        "module.field.board_paths.model_dir": "Wohin die Modelle auf dem Board kommen",
        "module.field.board_paths.lib_dir": "Wohin die Laufzeit-Bibliotheken auf dem Board kommen",
        "module.field.sdk.toolkit": "Das Toolkit des Herstellers, das umwandelt, z. B. HailoRT DFC",
        "module.field.sdk.version": "Seine Version, z. B. 3.27.0",
        "module.field.sdk.runtime_key":
            "Der Schlüssel der Probe für die Laufzeit-Version des Boards, z. B. HAILO_RUNTIME_VERSION",
        "module.field.sdk.runtime_name": "Der Name der Laufzeit, wie du ihn liest, z. B. libhailort",
        "module.field.sdk.driver_key": "Der Schlüssel der Probe für die Version des NPU-Treibers auf dem Board",
        "module.field.sdk.driver_min": "Die Mindestversion des Treibers (darunter hält der Build an)",
        "module.field.sdk.driver_recommended": "Die empfohlene Version des Treibers (darunter kommt eine Warnung)",
        "module.field.sdk.also": "Weitere Versionen zur Wahl, je Hauptversion eine, jede im Image installiert",
        "module.field.sdk.also.version": "Ihre Version, z. B. 2.9.1",
        "module.field.vendor_files": (
            "Hersteller-Dateien, die nicht weitergegeben werden dürfen: Du holst sie mit deiner eigenen Zustimmung "
            "zur Lizenz"),
        "module.field.vendor_files.name": (
            "Der Name der Datei, wie der Hersteller sie veröffentlicht, z. B. "
            "vendor_sdk-2.1.0-py3-none-linux_x86_64.whl"),
        "module.field.vendor_files.url": (
            "Die Download-Seite des Herstellers (wo du dich anmeldest und sie herunterlädst), oder die Datei selbst, "
            "wenn `direct` gesetzt ist"),
        "module.field.vendor_files.licence_url": "Wo die Lizenz des Herstellers für die Datei steht",
        "module.field.vendor_files.purpose": "Wofür die Datei da ist, in wenigen Worten",
        "module.field.vendor_files.sha256": (
            "Der sha256 der Datei, wenn der Hersteller ihn veröffentlicht (dann wird eine Datei mit einem anderen "
            "abgelehnt); leer: Du bestätigst den eigenen der Datei"),
        "module.field.vendor_files.dest": (
            "Wohin das Build-Image sie bekommt, z. B. /opt/vendor/sdk.whl (eine Toolchain, die der Build braucht); "
            "leer: nur für das Board, du installierst sie dort"),
        "module.field.vendor_files.size":
            "Die Größe der Datei in Bytes, wenn der Hersteller sie veröffentlicht (nötig mit direct)",
        "module.field.vendor_files.executable":
            "Das Build-Image führt sie aus (ein Compiler- oder Konverter-Programm)",
        "module.field.vendor_files.direct": (
            "Die Adresse ist die Datei selbst auf einem öffentlichen Server ohne Anmeldung: Das Framework darf sie "
            "herunterladen, nachdem du der Lizenz zugestimmt hast"),
        "module.field.vendor_files.licence_file": (
            "Der Lizenztext im Target-Ordner (licences/NAME.txt), wenn die Lizenz erlaubt, ihren Text mitzuliefern; "
            "leer: wird von licence_url gelesen"),
        "module.field.notes": "Ein Hinweis, den der Builder beim Format zeigt",
        "module.field.quantize_on": (
            "Wo der Konverter auf dem Build-Rechner quantisiert: cpu (im RAM, wie llama.cpp, RKNN und RKLLM) oder "
            "gpu (im Grafikspeicher, wie AWQ, GPTQ und EXL3)"),
        "module.field.gpu_memory": (
            "Mit gpu: das ganze Modell im Grafikspeicher (model) oder Schicht für Schicht kalibriert (layer, wie "
            "AWQ, GPTQ und EXL3); leer mit gpu heißt model"),
    },
}
