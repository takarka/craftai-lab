import 'package:flutter/foundation.dart';
import 'package:material_ui/material_ui.dart';

import 'gallery/app.dart';

void main() {
  if (kReleaseMode) {
    throw StateError('The UI Kit entrypoint is development-only.');
  }
  runApp(const BuilderGalleryApp());
}
