import 'package:citizen_app/screens/report_screen.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  testWidgets('offers only the four supported violation types', (tester) async {
    tester.view.physicalSize = const Size(1440, 2400);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);

    await tester.pumpWidget(const MaterialApp(home: ReportScreen()));

    expect(
      supportedViolationTypes.keys,
      ['NO_HELMET', 'TRIPLE_RIDING', 'WRONG_SIDE', 'MOBILE_PHONE'],
    );
    expect(
      supportedViolationTypes.values,
      ['No Helmet', 'Triple Riding', 'Wrong Side', 'Mobile Phone Usage'],
    );

    await tester.tap(find.byType(DropdownButtonFormField<String>));
    await tester.pumpAndSettle();

    for (final label in supportedViolationTypes.values) {
      expect(find.text(label), findsWidgets);
    }
    expect(find.text('Overspeeding'), findsNothing);
    expect(find.text('Signal Violation'), findsNothing);
    expect(find.text('Other'), findsNothing);
  });
}
