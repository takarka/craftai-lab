import 'package:material_ui/material_ui.dart';
import 'package:go_router/go_router.dart';

/// Legacy entry points now lead to the per-agent actions.
Future<void> showResetConfirmationDialog(
  BuildContext context, {
  required String ownerId,
}) async {
  context.go('/agents');
}
