part of 'main.dart';

bool isJavaAnswer(String s) =>
    s.contains('public static void main(') && s.contains('class ');

Widget promptText(String text, {double size = 19}) {
  if (hasMath(text)) return answerMarkdown(text);
  final lines = text.trim().split('\n');
  Widget heading(String value) => Text(
    value,
    style: bold.copyWith(fontFamily: readingFace, fontSize: size, height: 1.55),
  );
  if (lines.length == 1) return heading(text);
  return Column(
    crossAxisAlignment: CrossAxisAlignment.start,
    children: [
      heading(lines.first),
      for (final line in lines.skip(1))
        if (line.trim().isNotEmpty)
          Padding(
            padding: const EdgeInsets.only(top: 8),
            child:
                [
                  'Problem Statement',
                  'Requirements',
                  'Functional Requirements',
                ].contains(line.trim())
                ? label('// $line')
                : SelectableText(
                    line,
                    style: const TextStyle(
                      fontFamily: readingFace,
                      fontSize: 15.5,
                      height: 1.52,
                      color: ink,
                    ),
                  ),
          ),
    ],
  );
}

Widget referenceText(String answer) => isJavaAnswer(answer)
    ? JavaListing(answer, key: ValueKey(answer))
    : hasMath(answer)
    ? answerMarkdown(answer)
    : SelectableText(
        answer.isEmpty ? '暂无参考答案' : answer,
        style: const TextStyle(
          fontFamily: readingFace,
          fontSize: 16,
          height: 1.7,
        ),
      );

class JavaListing extends StatefulWidget {
  final String code;
  const JavaListing(this.code, {super.key});
  @override
  State<JavaListing> createState() => _JavaListingState();
}

class _JavaListingState extends State<JavaListing> {
  bool wrap = false;
  @override
  Widget build(BuildContext context) {
    final listing = SelectableText(
      widget.code,
      style: const TextStyle(
        fontFamily: 'monospace',
        fontSize: 13.5,
        height: 1.6,
        color: ink,
      ),
    );
    return Container(
      color: paper,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Container(
            padding: const EdgeInsets.only(left: 12),
            decoration: const BoxDecoration(
              color: chip,
              border: Border(top: BorderSide(color: ink, width: 2)),
            ),
            child: Row(
              children: [
                Expanded(
                  child: label(
                    '// JAVA   ${widget.code.split("\n").length} LINES',
                  ),
                ),
                IconButton(
                  tooltip: wrap ? '恢复横向滚动' : '自动换行',
                  icon: Icon(Icons.wrap_text, color: wrap ? ink : muted),
                  style: IconButton.styleFrom(
                    backgroundColor: wrap ? lime : null,
                  ),
                  onPressed: () => setState(() => wrap = !wrap),
                ),
                IconButton(
                  tooltip: '复制完整代码',
                  icon: const Icon(Icons.copy_outlined, size: 19),
                  onPressed: () async {
                    await Clipboard.setData(ClipboardData(text: widget.code));
                    msg('已复制完整代码');
                  },
                ),
              ],
            ),
          ),
          Padding(
            padding: const EdgeInsets.all(12),
            child: wrap
                ? listing
                : SingleChildScrollView(
                    scrollDirection: Axis.horizontal,
                    child: listing,
                  ),
          ),
        ],
      ),
    );
  }
}

final _displayMath = RegExp(r'\$\$([\s\S]+?)\$\$|\\\[([\s\S]+?)\\\]');
bool hasMath(String s) => _displayMath.hasMatch(s);

Widget answerMarkdown(String content) {
  if (!hasMath(content)) return _markdown(content);
  final parts = <Widget>[];
  void paragraph(String text) {
    if (text.trim().isNotEmpty) parts.add(_markdown(text.trim()));
  }

  var start = 0;
  for (final m in _displayMath.allMatches(content)) {
    paragraph(content.substring(start, m.start));
    final tex = (m[1] ?? m[2]!).trim();
    parts.add(
      Container(
        color: paper,
        padding: const EdgeInsets.symmetric(vertical: 10),
        child: SingleChildScrollView(
          scrollDirection: Axis.horizontal,
          child: Padding(
            padding: const EdgeInsets.symmetric(horizontal: 8),
            child: Math.tex(
              tex,
              mathStyle: MathStyle.display,
              textStyle: const TextStyle(fontSize: 18, color: ink),
              onErrorFallback: (_) =>
                  SelectableText(tex, key: const ValueKey('math-error')),
            ),
          ),
        ),
      ),
    );
    start = m.end;
  }
  paragraph(content.substring(start));
  return Column(
    crossAxisAlignment: CrossAxisAlignment.stretch,
    spacing: 9,
    children: parts,
  );
}

Widget _markdown(String content) => SelectionArea(
  child: MarkdownBody(
    data: content,
    softLineBreak: true,
    imageBuilder: (uri, title, alt) => Text(alt ?? '图片'),
    styleSheet: MarkdownStyleSheet(
      p: const TextStyle(
        color: ink,
        height: 1.65,
        fontSize: 16,
        fontFamily: readingFace,
      ),
      h1: bold.copyWith(fontSize: 22),
      h2: bold.copyWith(fontSize: 20),
      h3: bold.copyWith(fontSize: 18),
      blockSpacing: 12,
      codeblockDecoration: const BoxDecoration(color: chip),
      blockquoteDecoration: const BoxDecoration(
        color: paper,
        border: Border(left: BorderSide(color: ink, width: 3)),
      ),
    ),
  ),
);

Widget questionMeter(int current, int total, String chapter, String kind) =>
    Column(
      children: [
        Row(
          children: [
            label('/// Q'),
            const SizedBox(width: 6),
            cut(
              Container(
                color: ink,
                padding: const EdgeInsets.fromLTRB(9, 0, 12, 0),
                child: Text(
                  current.toString().padLeft(3, '0'),
                  style: bold.copyWith(
                    color: Colors.white,
                    fontSize: 19,
                    fontWeight: FontWeight.w900,
                    fontVariations: wide,
                  ),
                ),
              ),
            ),
            label(' / $total'),
            const SizedBox(width: 8),
            Expanded(
              child: Text(
                chapter,
                textAlign: TextAlign.right,
                overflow: TextOverflow.ellipsis,
                style: const TextStyle(color: muted, fontSize: 12),
              ),
            ),
            const SizedBox(width: 6),
            Container(
              decoration: BoxDecoration(border: Border.all(color: ink)),
              padding: const EdgeInsets.symmetric(horizontal: 5, vertical: 2),
              child: Text(kind, style: bold.copyWith(fontSize: 12)),
            ),
          ],
        ),
        const SizedBox(height: 6),
        Semantics(
          label: '第 $current 题，共 $total 题',
          child: Row(
            children: [
              for (var i = 0; i < 24; i++)
                Expanded(
                  child: Container(
                    height: 5,
                    margin: const EdgeInsets.only(right: 2),
                    color: const Color(0xffdfe2d8),
                    alignment: Alignment.centerLeft,
                    child: FractionallySizedBox(
                      widthFactor: (24 * current / total - i).clamp(0.0, 1.0),
                      child: const ColoredBox(
                        color: ink,
                        child: SizedBox.expand(),
                      ),
                    ),
                  ),
                ),
            ],
          ),
        ),
      ],
    );

Widget chapterHeading(int index, int total, String name) => Column(
  crossAxisAlignment: CrossAxisAlignment.start,
  children: [
    Row(
      children: [
        Text(
          index.toString().padLeft(2, '0'),
          style: TextStyle(
            fontFamily: 'Saira',
            fontVariations: wide,
            fontSize: 34,
            height: 1.2,
            fontWeight: FontWeight.w900,
            foreground: Paint()
              ..style = PaintingStyle.stroke
              ..strokeWidth = 1.25
              ..color = ink,
          ),
        ),
        const SizedBox(width: 9),
        Expanded(child: label('///  CHAPTER / $total')),
        Text(
          '////////',
          style: bold.copyWith(color: Colors.black26, fontSize: 14),
        ),
      ],
    ),
    const Divider(color: chip, height: 24),
    title(name, 21),
    const Divider(color: chip, height: 28),
  ],
);

Widget readingTable(List data) => LayoutBuilder(
  builder: (context, c) {
    final n = data.fold<int>(1, (n, row) => math.max(n, row.length as int));
    return SingleChildScrollView(
      scrollDirection: Axis.horizontal,
      child: Table(
        defaultColumnWidth: FixedColumnWidth(math.max(144, c.maxWidth / n)),
        border: TableBorder.all(color: const Color(0xffc8cbc0)),
        children: [
          for (int i = 0; i < data.length; i++)
            TableRow(
              decoration: BoxDecoration(color: i == 0 ? chip : paper),
              children: [
                for (int j = 0; j < n; j++)
                  Padding(
                    padding: const EdgeInsets.all(9),
                    child: Text(
                      j < data[i].length ? txt(data[i][j]) : '',
                      style: TextStyle(
                        height: 1.55,
                        fontSize: 15,
                        fontWeight: i == 0
                            ? FontWeight.bold
                            : FontWeight.normal,
                      ),
                    ),
                  ),
              ],
            ),
        ],
      ),
    );
  },
);

class ChapterImage extends StatefulWidget {
  final int source;
  final J block;
  const ChapterImage(this.source, this.block, {super.key});
  @override
  State<ChapterImage> createState() => _ChapterImageState();
}

class _ChapterImageState extends State<ChapterImage> {
  late Future<Uint8List> image = load();
  Future<Uint8List> load() async {
    final asset = widget.block['asset'];
    final k = study.key(
      'figure_${study.sid}_${widget.source}_${asset.toString().replaceAll('.', '_')}',
    );
    final old = await Vault.read(k);
    if (old is String) return base64Decode(old);
    final response = await study.api.call(
      '/study/figures/${widget.source}/$asset',
    );
    final encoded = (response['url'] as String).split(',').last;
    final bytes = base64Decode(encoded);
    try {
      await Vault.put(k, encoded);
    } on PlatformException {
      /* Render even when storage is full. */
    }
    return bytes;
  }

  @override
  Widget build(BuildContext context) => FutureBuilder<Uint8List>(
    future: image,
    builder: (context, s) {
      if (s.hasError) {
        return TextButton(
          onPressed: () => setState(() {
            image = load();
          }),
          child: const Text('重试加载插图'),
        );
      }
      if (!s.hasData) {
        return const SizedBox(
          height: 75,
          child: Center(child: CircularProgressIndicator()),
        );
      }
      final picture = Image.memory(
        s.data!,
        semanticLabel: txt(widget.block['alt']),
        fit: BoxFit.contain,
      );
      return GestureDetector(
        onTap: () => showDialog<void>(
          context: context,
          builder: (ctx) => Dialog.fullscreen(
            child: SafeArea(
              child: Stack(
                children: [
                  Positioned.fill(
                    child: InteractiveViewer(maxScale: 6, child: picture),
                  ),
                  const Positioned(top: 0, right: 0, child: CloseButton()),
                ],
              ),
            ),
          ),
        ),
        child: picture,
      );
    },
  );
}
