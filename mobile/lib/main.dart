import 'dart:convert';
import 'package:flutter_math_fork/flutter_math.dart' show Math, MathStyle;
import 'package:flutter_markdown_plus/flutter_markdown_plus.dart';
import 'dart:async';
import 'dart:io';
import 'dart:math' as math;
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'data.dart';
part 'home.dart';
part 'practice.dart';
part 'tools.dart';
part 'reading.dart';

const ink = Color(0xff22241f),
    lime = Color(0xffd9ed35),
    paper = Color(0xfffbfcf8),
    chip = Color(0xffe2e4dc),
    muted = Color(0xff61645c),
    good = Color(0xffdcefdc),
    bad = Color(0xfff9deda),
    partial = Color(0xffffedba);
const gap = SizedBox(height: 14);
const chinese = ['NotoSansSC'];
const wide = [FontVariation('wdth', 125)];
const bold = TextStyle(
  fontFamily: 'Saira',
  fontFamilyFallback: chinese,
  fontWeight: FontWeight.w700,
  color: ink,
  letterSpacing: 0,
);
const readingFace = 'NotoSansSC';
final study = Study();
final nav = GlobalKey<NavigatorState>();
final messenger = GlobalKey<ScaffoldMessengerState>();
void msg(Object e) {
  final text = e is IOException || e is TimeoutException
      ? '网络不可用，请检查连接或使用已下载课程'
      : e is PlatformException
      ? '本机安全存储异常，请检查设备'
      : e.toString();
  messenger.currentState
    ?..hideCurrentSnackBar()
    ..showSnackBar(
      SnackBar(content: Text(text), duration: const Duration(seconds: 4)),
    );
}

Future<void> safe(Future<void> Function() action) async {
  try {
    await action();
  } catch (e) {
    if (e is Fault && e.status == 401 && study.user.isNotEmpty) {
      await study.clear();
      nav.currentState?.pushAndRemoveUntil(
        MaterialPageRoute(builder: (_) => const SignIn()),
        (_) => false,
      );
    }
    if (e is IOException || e is TimeoutException) study.online = false;
    msg(e);
  }
}

Future<void> showPage(Widget w) async {
  await nav.currentState!.push(MaterialPageRoute(builder: (_) => w));
}

Future<bool> confirm(BuildContext c, String label, String body) async =>
    await showDialog<bool>(
      context: c,
      builder: (d) => AlertDialog(
        shape: const RoundedRectangleBorder(),
        title: Text(label),
        content: Text(body),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(d, false),
            child: const Text('取消'),
          ),
          btn(label, () => Navigator.pop(d, true)),
        ],
      ),
    ) ??
    false;

class Cut extends CustomClipper<Path> {
  const Cut();
  @override
  Path getClip(Size s) => Path()
    ..lineTo(s.width, 0)
    ..lineTo(s.width, s.height - 10)
    ..lineTo(s.width - 10, s.height)
    ..lineTo(0, s.height)
    ..close();
  @override
  bool shouldReclip(Cut old) => false;
}

Widget cut(Widget child) => ClipPath(clipper: const Cut(), child: child);
Widget label(String s, {double size = 11}) => Text(
  s.toUpperCase(),
  style: TextStyle(
    fontFamily: 'Saira',
    fontFamilyFallback: chinese,
    fontVariations: wide,
    fontWeight: FontWeight.w800,
    letterSpacing: size * .13,
    fontSize: size,
    color: muted,
  ),
);
Widget title(String s, [double size = 23]) =>
    Text(s, style: bold.copyWith(fontSize: size, height: 1.3));
Widget btn(String s, VoidCallback? on, {Color color = lime, IconData? icon}) =>
    cut(
      Material(
        color: on == null ? chip : color,
        child: InkWell(
          onTap: on,
          child: Container(
            constraints: const BoxConstraints(minHeight: 48, minWidth: 48),
            padding: const EdgeInsets.symmetric(horizontal: 13, vertical: 9),
            child: Row(
              mainAxisSize: MainAxisSize.min,
              mainAxisAlignment: MainAxisAlignment.center,
              children: [
                if (icon != null) ...[
                  Icon(
                    icon,
                    size: 19,
                    color: color == ink ? Colors.white : ink,
                  ),
                  const SizedBox(width: 6),
                ],
                Flexible(
                  child: Text(
                    s,
                    style: bold.copyWith(
                      color: on == null
                          ? Colors.grey
                          : color == ink
                          ? Colors.white
                          : ink,
                    ),
                  ),
                ),
              ],
            ),
          ),
        ),
      ),
    );

// Reuse the web panel's cut edge and 45-degree hatch without adding row height.
class _PanelRule extends CustomPainter {
  const _PanelRule({this.compact = false});
  final bool compact;

  @override
  void paint(Canvas canvas, Size size) {
    final w = size.width;
    if (w < 80) return;
    final y = size.height - 3;
    final rule = Paint()..color = const Color(0xffcdd0c6);
    final start = compact ? 0.0 : 30.0;
    canvas.drawRect(Rect.fromLTWH(start, y - .5, w - start - 42, 1), rule);
    if (!compact) {
      canvas.drawPath(
        Path()
          ..moveTo(0, y - 1.5)
          ..lineTo(26, y - 1.5)
          ..lineTo(23, y + 1.5)
          ..lineTo(0, y + 1.5)
          ..close(),
        Paint()..color = ink,
      );
    }
    rule
      ..color = const Color(0xffb5b9ae)
      ..strokeWidth = 1.45;
    for (var i = 0; i < 6; i++) {
      final x = w - 1 - 6.0 * i;
      canvas.drawLine(Offset(x - 5, y + 2.5), Offset(x, y - 2.5), rule);
    }
  }

  @override
  bool shouldRepaint(_PanelRule oldDelegate) => compact != oldDelegate.compact;
}

Widget line(
  String name,
  VoidCallback on, {
  String? detail,
  IconData? icon,
  Widget? end,
  Widget? leading,
}) => CustomPaint(
  foregroundPainter: _PanelRule(compact: icon == null),
  child: ListTile(
    contentPadding: const EdgeInsets.symmetric(horizontal: 4, vertical: 4),
    onTap: on,
    leading: leading ?? (icon == null ? null : Icon(icon, color: ink)),
    title: Text(name, style: bold),
    subtitle: detail == null ? null : Text(detail),
    trailing: end ?? const Icon(Icons.arrow_outward, size: 20),
  ),
);

class StarButton extends StatefulWidget {
  final J question;
  final VoidCallback? changed;
  final bool expanded;
  const StarButton(
    this.question, {
    this.changed,
    this.expanded = false,
    super.key,
  });
  @override
  State<StarButton> createState() => _StarButtonState();
}

class _StarButtonState extends State<StarButton> {
  bool saving = false;
  Future<void> toggle() async {
    if (saving) return;
    final id = study.questionId(widget.question);
    final save = !study.favorite(widget.question);
    setState(() => saving = true);
    await safe(() async {
      await study.setStar(id, save);
      if (study.starsPending) msg('已保存在本机，联网刷新后同步');
    });
    if (mounted) {
      setState(() => saving = false);
      widget.changed?.call();
    }
  }

  @override
  Widget build(BuildContext context) {
    final saved = study.favorite(widget.question);
    final name = saved ? '取消收藏' : '收藏题目';
    final icon = Icon(
      saved ? Icons.star : Icons.star_border,
      size: 21,
      color: ink,
    );
    return Semantics(
      toggled: saved,
      child: widget.expanded
          ? Tooltip(
              message: name,
              child: cut(
                Material(
                  color: saved ? lime : chip,
                  child: InkWell(
                    onTap: saving ? null : toggle,
                    child: Container(
                      constraints: const BoxConstraints(minHeight: 48),
                      padding: const EdgeInsets.symmetric(horizontal: 10),
                      child: Row(
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          icon,
                          const SizedBox(width: 5),
                          Text(saved ? '已收藏' : '收藏', style: bold),
                        ],
                      ),
                    ),
                  ),
                ),
              ),
            )
          : IconButton(
              tooltip: name,
              onPressed: saving ? null : toggle,
              icon: icon,
            ),
    );
  }
}

Widget brand() => Row(
  mainAxisSize: MainAxisSize.min,
  children: [
    Image.asset('assets/0.png', width: 30),
    const SizedBox(width: 8),
    Text(
      'RE:CALL',
      style: bold.copyWith(
        fontFamily: 'Saira',
        fontWeight: FontWeight.w800,
        fontVariations: const [
          FontVariation('wdth', 125),
          FontVariation('wght', 850),
        ],
        letterSpacing: -1,
        fontSize: 25,
      ),
    ),
  ],
);
Widget ground(Widget child, {bool practice = false}) => Stack(
  fit: StackFit.expand,
  children: [
    Positioned(
      top: 0,
      right: -50,
      width: 370,
      child: IgnorePointer(
        child: Opacity(
          opacity: practice ? 0.12 : 0.055,
          child: Image.asset('assets/-1.png', excludeFromSemantics: true),
        ),
      ),
    ),
    if (practice)
      Positioned(
        left: -82,
        bottom: -34,
        width: 310,
        child: IgnorePointer(
          child: RotatedBox(
            quarterTurns: 2,
            child: Opacity(
              opacity: .105,
              child: Image.asset('assets/-1.png', excludeFromSemantics: true),
            ),
          ),
        ),
      ),
    child,
  ],
);
Widget section(String en, String cn) => Padding(
  padding: const EdgeInsets.only(top: 20, bottom: 10),
  child: Column(
    crossAxisAlignment: CrossAxisAlignment.start,
    children: [label('// $en'), title(cn)],
  ),
);
void main() {
  WidgetsFlutterBinding.ensureInitialized();
  runApp(const Recall());
}

class Recall extends StatelessWidget {
  const Recall({super.key});
  @override
  Widget build(BuildContext context) => MaterialApp(
    navigatorKey: nav,
    scaffoldMessengerKey: messenger,
    debugShowCheckedModeBanner: false,
    title: 'RE:CALL',
    themeMode: ThemeMode.light,
    theme: ThemeData(
      fontFamily: 'Saira',
      fontFamilyFallback: chinese,
      textTheme: const TextTheme(
        bodyMedium: TextStyle(
          fontSize: 15,
          height: 1.6,
          letterSpacing: 0,
          color: ink,
        ),
        bodyLarge: TextStyle(
          fontSize: 16,
          height: 1.6,
          letterSpacing: 0,
          color: ink,
        ),
        titleMedium: TextStyle(fontSize: 16, letterSpacing: 0, color: ink),
      ),
      scaffoldBackgroundColor: Colors.white,
      colorScheme: ColorScheme.fromSeed(
        seedColor: ink,
        primary: ink,
        surface: Colors.white,
      ),
      appBarTheme: const AppBarTheme(
        backgroundColor: paper,
        scrolledUnderElevation: 0,
        foregroundColor: ink,
        titleTextStyle: TextStyle(
          fontFamily: 'Saira',
          fontFamilyFallback: chinese,
          letterSpacing: 0,
          color: ink,
          fontSize: 18,
          fontWeight: FontWeight.bold,
        ),
      ),
      inputDecorationTheme: const InputDecorationTheme(
        border: OutlineInputBorder(borderRadius: BorderRadius.zero),
        filled: true,
        fillColor: Colors.white,
      ),
      chipTheme: const ChipThemeData(
        shape: BeveledRectangleBorder(
          borderRadius: BorderRadius.only(bottomRight: Radius.circular(9)),
        ),
        showCheckmark: false,
        side: BorderSide.none,
        backgroundColor: chip,
        selectedColor: lime,
        labelStyle: TextStyle(
          color: ink,
          fontWeight: FontWeight.bold,
          fontSize: 13,
        ),
      ),
      switchTheme: SwitchThemeData(
        thumbColor: WidgetStateProperty.all(ink),
        trackColor: WidgetStateProperty.resolveWith(
          (states) => states.contains(WidgetState.selected) ? lime : chip,
        ),
        trackOutlineColor: WidgetStateProperty.all(Colors.transparent),
      ),
      dividerColor: chip,
      progressIndicatorTheme: const ProgressIndicatorThemeData(color: ink),
    ),
    home: const SignIn(),
  );
}

class SignIn extends StatefulWidget {
  const SignIn({super.key});
  @override
  State<SignIn> createState() => _SignInState();
}

class _SignInState extends State<SignIn> {
  final name = TextEditingController(), password = TextEditingController();
  bool join = false, busy = true, visible = false;
  String failure = '';
  @override
  void initState() {
    super.initState();
    restore();
  }

  Future<void> restore() async {
    try {
      await study.init();
      if (study.user.isNotEmpty) {
        go();
        return;
      }
    } catch (e) {
      failure = e.toString();
    }
    if (mounted) setState(() => busy = false);
  }

  void go() {
    if (mounted) {
      Navigator.pushReplacement(
        context,
        MaterialPageRoute(builder: (_) => const Home()),
      );
    }
  }

  Future<void> submit() async {
    if (busy) return;
    setState(() {
      busy = true;
      failure = '';
    });
    try {
      final id = join
          ? name.text.trim().split('#').last.toUpperCase()
          : name.text.trim();
      if (join) {
        final r = await study.api.call('/invitations/preview', {'code': id});
        if (!mounted ||
            !await confirm(
              context,
              '确认注册',
              '${r["nickname"] ?? r["username"]} · ${r["username"]}\n本机将绑定为注册设备。',
            )) {
          return;
        }
      }
      await study.login(id, password.text, join);
      go();
    } catch (e) {
      failure = e is Fault
          ? e.message
          : e is PlatformException
          ? '本机密钥不可用'
          : '无法连接 RE:CALL，请检查网络后重试';
    } finally {
      if (mounted) setState(() => busy = false);
    }
  }

  @override
  void dispose() {
    password.dispose();
    name.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    body: SafeArea(
      child: ground(
        ListView(
          padding: const EdgeInsets.all(22),
          children: [
            brand(),
            Image.asset(
              'assets/1.png',
              height: MediaQuery.sizeOf(context).height * .22,
            ),
            Container(
              padding: const EdgeInsets.all(20),
              decoration: const BoxDecoration(
                color: paper,
                border: Border(top: BorderSide(width: 3, color: ink)),
              ),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  label(join ? '// INVITATION' : '// SIGN IN'),
                  title(join ? '邀请注册' : '账号登录', 30),
                  gap,
                  const Text('RE:CALL 智能考试复习系统'),
                  gap,
                  TextField(
                    controller: name,
                    decoration: InputDecoration(
                      labelText: join ? '邀请码或邀请链接' : '用户名',
                      prefixIcon: const Icon(Icons.person_outline),
                    ),
                    textInputAction: TextInputAction.next,
                  ),
                  gap,
                  TextField(
                    controller: password,
                    obscureText: !visible,
                    decoration: InputDecoration(
                      labelText: join ? '设置密码（至少 8 位）' : '密码',
                      prefixIcon: const Icon(Icons.lock_outline),
                      suffixIcon: IconButton(
                        onPressed: () => setState(() => visible = !visible),
                        icon: Icon(
                          visible ? Icons.visibility_off : Icons.visibility,
                        ),
                      ),
                    ),
                    onSubmitted: (_) => submit(),
                  ),
                  gap,
                  if (failure.isNotEmpty)
                    SelectableText(
                      failure,
                      style: const TextStyle(color: Color(0xff98372b)),
                    ),
                  if (busy) const LinearProgressIndicator(),
                  gap,
                  btn(
                    join ? '注册并登录' : '登录',
                    busy ? null : submit,
                    icon: Icons.arrow_forward,
                    color: ink,
                  ),
                  TextButton(
                    onPressed: busy
                        ? null
                        : () => setState(() {
                            join = !join;
                            failure = '';
                            name.clear();
                            password.clear();
                          }),
                    child: Text(join ? '返回账号登录' : '使用邀请码注册'),
                  ),
                ],
              ),
            ),
            gap,
            const Text(
              '仅限受邀用户 · App 需要独立的设备名额',
              textAlign: TextAlign.center,
              style: TextStyle(fontSize: 12, color: muted),
            ),
          ],
        ),
      ),
    ),
  );
}
