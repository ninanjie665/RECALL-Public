part of 'main.dart';

class Preview extends StatelessWidget {
  final List<J> wrong;
  const Preview(this.wrong, {super.key});
  @override
  Widget build(BuildContext context) {
    final groups = [
      wrong,
      study.qs.where(subjective).toList(),
      study.qs.where((q) => !subjective(q)).toList(),
    ];
    return DefaultTabController(
      length: 4,
      child: Scaffold(
        appBar: AppBar(
          title: const Text('考前速览'),
          bottom: const TabBar(
            isScrollable: true,
            tabAlignment: TabAlignment.start,
            indicatorColor: lime,
            indicatorWeight: 4,
            tabs: [
              Tab(text: '待巩固'),
              Tab(text: '主观原文'),
              Tab(text: '客观答案'),
              Tab(text: '我的记忆'),
            ],
          ),
        ),
        body: TabBarView(
          children: [
            for (final qs in groups)
              qs.isEmpty
                  ? const Center(child: Text('暂无内容'))
                  : ListView.builder(
                      itemCount: qs.length,
                      padding: const EdgeInsets.all(18),
                      itemBuilder: (c, i) {
                        final q = qs[i];
                        return Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Row(
                              children: [
                                Expanded(
                                  child: label(
                                    '// ${i + 1}  ${kinds[q["kind"]]}',
                                  ),
                                ),
                                StarButton(q),
                              ],
                            ),
                            promptText(q['question'], size: 17),
                            gap,
                            if (q['terms'] != null)
                              for (final (j, t) in strings(q['terms']).indexed)
                                Text(
                                  '$t → ${strings(q["options"])[ref(q).codeUnitAt(j) - 65]}',
                                )
                            else
                              referenceText(ref(q)),
                            gap,
                            Text(txt(q['explanation'])),
                            Text(
                              txt(q['source_reference']),
                              style: const TextStyle(
                                fontSize: 12,
                                color: muted,
                              ),
                            ),
                            const Divider(height: 34),
                          ],
                        );
                      },
                    ),
            const SingleChildScrollView(
              padding: EdgeInsets.all(18),
              child: Notes(current: true),
            ),
          ],
        ),
      ),
    );
  }
}

Future<void> saveNote(J q, String content) async {
  await study.api.call('/memories', {
    'point_id': q['point_id'] ?? q['id'],
    'question_id': q['question_id'],
    'category': '复习笔记',
    'content': content,
  });
  study.notes = rows(await study.api.call('/memories'));
  await study.persist();
  msg('已保存至记忆库');
}

void assistant(BuildContext context, J q, String value) {
  showModalBottomSheet(
    useSafeArea: true,
    isScrollControlled: true,
    context: context,
    builder: (_) => Bot(q, value),
  );
}

class Bot extends StatefulWidget {
  final J q;
  final String answer;
  const Bot(this.q, this.answer, {super.key});
  @override
  State<Bot> createState() => _BotState();
}

class _BotState extends State<Bot> {
  final input = TextEditingController();
  final scroll = ScrollController();
  final messages = <J>[];
  bool busy = false;
  @override
  void dispose() {
    input.dispose();
    scroll.dispose();
    super.dispose();
  }

  Future<void> ask(String action) async {
    if (busy) return;
    final text = input.text.trim();
    if (text.isEmpty && action == 'ask') return;
    final previous = messages
        .map((e) => '${e["prompt"]}\n${e["answer"]}')
        .join('\n');
    setState(() => busy = true);
    await safe(() async {
      final result = await study.api.call('/assistant', {
        'point_id': widget.q['point_id'] ?? widget.q['id'],
        'question_id': widget.q['question_id'],
        'action': action,
        'question': text,
        'answer': widget.answer,
        'previous': previous.substring(math.max(previous.length - 4500, 0)),
        'chinese': true,
      });
      if (!mounted) return;
      messages.add({
        ...result,
        'prompt': text.isNotEmpty
            ? text
            : action == 'explain'
            ? '理解与解释'
            : '简化与记忆',
      });
      input.clear();
      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (scroll.hasClients) scroll.jumpTo(scroll.position.maxScrollExtent);
      });
    });
    if (mounted) setState(() => busy = false);
  }

  @override
  Widget build(BuildContext context) => Padding(
    padding: EdgeInsets.only(bottom: MediaQuery.viewInsetsOf(context).bottom),
    child: DraggableScrollableSheet(
      expand: false,
      initialChildSize: .78,
      minChildSize: .35,
      maxChildSize: 1,
      builder: (c, drag) => SafeArea(
        child: Column(
          children: [
            SizedBox(
              height: 68,
              child: ListView(
                controller: drag,
                physics: const AlwaysScrollableScrollPhysics(),
                children: [
                  Center(child: Container(width: 48, height: 4, color: muted)),
                  ListTile(
                    leading: const Icon(Icons.auto_awesome),
                    title: title('AI 复习助手', 19),
                    trailing: IconButton(
                      onPressed: () => Navigator.pop(c),
                      icon: const Icon(Icons.close),
                    ),
                  ),
                ],
              ),
            ),
            Container(
              color: chip,
              padding: const EdgeInsets.all(8),
              width: double.infinity,
              child: Text(
                txt(widget.q['question'] ?? widget.q['knowledge_point']),
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
              ),
            ),
            Expanded(
              child: ListView(
                controller: scroll,
                padding: const EdgeInsets.all(16),
                children: [
                  for (final m in messages) ...[
                    Text(m['prompt'], style: bold),
                    gap,
                    answerMarkdown(m['answer']),
                    Text(
                      txt(m['reference']),
                      style: const TextStyle(fontSize: 12),
                    ),
                    Row(
                      children: [
                        TextButton(
                          onPressed: () => Clipboard.setData(
                            ClipboardData(text: m['answer']),
                          ),
                          child: const Text('复制'),
                        ),
                        TextButton(
                          onPressed: () =>
                              safe(() => saveNote(widget.q, m['answer'])),
                          child: const Text('保存记忆'),
                        ),
                      ],
                    ),
                  ],
                ],
              ),
            ),
            if (busy) const LinearProgressIndicator(),
            Row(
              mainAxisAlignment: MainAxisAlignment.spaceEvenly,
              children: [
                btn('理解与解释', busy ? null : () => ask('explain'), color: chip),
                btn('简化与记忆', busy ? null : () => ask('simplify'), color: chip),
              ],
            ),
            Padding(
              padding: const EdgeInsets.all(12),
              child: Row(
                children: [
                  Expanded(
                    child: TextField(
                      maxLength: 1000,
                      controller: input,
                      onSubmitted: (_) => ask('ask'),
                      decoration: const InputDecoration(
                        hintText: '自由提问…',
                        counterText: '',
                      ),
                    ),
                  ),
                  btn('↑', busy ? null : () => ask('ask')),
                ],
              ),
            ),
          ],
        ),
      ),
    ),
  );
}

class Notes extends StatefulWidget {
  final bool current;
  const Notes({this.current = false, super.key});
  @override
  State<Notes> createState() => _NotesState();
}

class _NotesState extends State<Notes> {
  String query = '';
  Future<void> edit(J e) async {
    final text = TextEditingController(text: e['content']);
    final result = await showDialog<String>(
      context: context,
      builder: (c) => AlertDialog(
        title: const Text('编辑记忆'),
        content: TextField(maxLines: 8, controller: text),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(c),
            child: const Text('取消'),
          ),
          btn('保存', () => Navigator.pop(c, text.text)),
        ],
      ),
    );
    if (result != null && result.trim().isNotEmpty) {
      await study.api.call('/memories/${e["id"]}', {
        'content': result,
        'shared': e['shared'] ?? false,
      }, 'PUT');
      e['content'] = result;
      await study.persist();
      if (mounted) setState(() {});
    }
  }

  @override
  Widget build(BuildContext context) {
    final notes = study.notes
        .where(
          (e) =>
              (!widget.current || e['subject_id'] == study.sid) &&
              norm(
                '${e["title"]} ${e["content"]} ${e["chapter"]}',
              ).contains(norm(query)),
        )
        .toList();
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        section('Memory', '个人记忆库'),
        TextField(
          decoration: const InputDecoration(hintText: '搜索知识点、笔记、章节'),
          onChanged: (v) => setState(() => query = v),
        ),
        gap,
        if (notes.isEmpty) const Text('暂无匹配内容。可从 AI 助手保存记忆。'),
        for (final e in notes) ...[
          label(txt(e['chapter'])),
          title(txt(e['title']), 17),
          gap,
          answerMarkdown(txt(e['content'])),
          if (e['own'] == true)
            Row(
              children: [
                TextButton(
                  onPressed: () => safe(() => edit(e)),
                  child: const Text('编辑'),
                ),
                TextButton(
                  onPressed: () => safe(() async {
                    if (!await confirm(context, '删除记忆', '此操作同步到网页版。')) return;
                    await study.api.call(
                      '/memories/${e["id"]}',
                      null,
                      'DELETE',
                    );
                    study.notes.remove(e);
                    await study.persist();
                    if (mounted) setState(() {});
                  }),
                  child: const Text('删除'),
                ),
              ],
            ),
          const Divider(),
        ],
      ],
    );
  }
}

class Reader extends StatelessWidget {
  const Reader({super.key});
  @override
  Widget build(BuildContext context) {
    final groups = <String, List<J>>{};
    for (final p in study.points) {
      if (p['content_type'] != 'questions') {
        (groups[txt(p['chapter_id'] ?? p['chapter_title'])] ??= []).add(p);
      }
    }
    return Scaffold(
      appBar: AppBar(title: const Text('知识点')),
      body: ListView(
        padding: const EdgeInsets.all(18),
        children: [
          if (groups.isEmpty) const Text('暂无讲义'),
          for (final g in groups.entries)
            line(
              txt(g.value.first['chapter_title'] ?? g.key),
              () => safe(() async {
                final id = g.value.first['id'];
                final k = 'reader2_$id';
                if (study.pack[k] == null && study.online) {
                  try {
                    study.pack[k] = await study.api.call('/study/chapters/$id');
                    await Vault.put(study.key('pack${study.sid}'), study.pack);
                  } on IOException {
                    study.online = false;
                  }
                }
                await showPage(
                  Chapter(
                    g.value,
                    rows(study.pack[k] ?? study.pack['chapter$id']),
                    number: groups.keys.toList().indexOf(g.key) + 1,
                    total: groups.length,
                  ),
                );
              }),
              detail: study.pack.containsKey('reader2_${g.value.first["id"]}')
                  ? '已缓存原文'
                  : '${g.value.length} 个知识点',
            ),
        ],
      ),
    );
  }
}

class Chapter extends StatefulWidget {
  final List<J> points, parts;
  final int number, total;
  const Chapter(
    this.points,
    this.parts, {
    this.number = 1,
    this.total = 1,
    super.key,
  });
  @override
  State<Chapter> createState() => _ChapterState();
}

class _ChapterState extends State<Chapter> {
  bool zh = false, loading = false;
  J get point => widget.points.first;
  String get key => 'zh${point["id"]}';
  @override
  Widget build(BuildContext context) {
    final translations = study.pack[key]?['translations'] ?? {};
    final related = study.qs
        .where((e) => e['chapter_id'] == point['chapter_id'])
        .toList();
    return Scaffold(
      appBar: AppBar(
        title: const Text('知识点'),
        actions: [
          IconButton(
            onPressed: () => assistant(context, point, ''),
            icon: const Icon(Icons.auto_awesome),
          ),
        ],
      ),
      body: SelectionArea(
        child: ListView(
          padding: const EdgeInsets.all(18),
          children: [
            chapterHeading(
              widget.number,
              widget.total,
              txt(point['chapter_title']),
            ),
            SwitchListTile(
              value: zh,
              title: const Text('显示翻译'),
              onChanged: loading ? null : (v) => setState(() => zh = v),
            ),
            if (zh && (study.pack[key]?['remaining'] ?? 1) > 0)
              btn(
                loading ? '正在翻译…' : '生成下一批译文',
                loading
                    ? null
                    : () => safe(() async {
                        setState(() => loading = true);
                        try {
                          study.pack[key] = await study.api.call(
                            '/study/chapters/${point["id"]}/translate',
                            {},
                          );
                          await Vault.put(
                            study.key('pack${study.sid}'),
                            study.pack,
                          );
                        } finally {
                          if (mounted) setState(() => loading = false);
                        }
                      }),
              ),
            if (widget.parts.isEmpty)
              for (final p in widget.points) ...[
                title(txt(p['knowledge_point']), 19),
                gap,
                if (hasMath(txt(p['original_definition'])))
                  answerMarkdown(txt(p['original_definition']))
                else
                  Text(
                    txt(p['original_definition']),
                    style: const TextStyle(height: 1.65, fontSize: 16),
                  ),
                if (zh) Text(txt(translations[p['original_definition']])),
                gap,
                Text(txt(p['simplified_explanation'])),
                gap,
              ],
            for (final part in widget.parts) ...[
              label(txt(part['name'])),
              gap,
              for (final b in rows(part['blocks'])) ...[
                if (b['type'] == 'image')
                  ChapterImage(
                    part['source_id'],
                    b,
                    key: ValueKey('${part["source_id"]}_${b["asset"]}'),
                  )
                else if (hasMath(txt(b['text'])) ||
                    txt(b['text']).startsWith('**'))
                  answerMarkdown(txt(b['text']))
                else if (b['rows'] != null)
                  readingTable(b['rows'])
                else
                  Text(
                    (b['type'] == 'bullet' ? '▪  ' : '') +
                        txt(b['text'] ?? b['alt']),
                    style: TextStyle(
                      height: 1.65,
                      fontSize: b['type'] == 'heading' ? 20 : 16,
                      fontWeight:
                          ['heading', 'subheading'].contains(b['type']) ||
                              txt(b['text']).startsWith('▌')
                          ? FontWeight.w800
                          : FontWeight.normal,
                      fontFamily: b['type'] == 'code'
                          ? 'monospace'
                          : readingFace,
                    ),
                  ),
                if (zh)
                  Text(
                    txt(b['zh'] ?? translations[b['text']]),
                    style: const TextStyle(color: muted),
                  ),
                gap,
              ],
            ],
            if (related.isNotEmpty)
              btn(
                '练习本章 ${related.length} 题',
                () => showPage(Practice(related)),
              ),
          ],
        ),
      ),
    );
  }
}

class Sources extends StatelessWidget {
  const Sources({super.key});
  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(title: const Text('原始资料')),
    body: FutureBuilder(
      future: study.api.call('/subjects/${study.sid}/sources'),
      builder: (c, s) {
        if (s.hasError) return const Center(child: Text('请联网查看原始资料'));
        if (!s.hasData) return const Center(child: CircularProgressIndicator());
        return ListView(
          padding: const EdgeInsets.all(16),
          children: [
            if (rows(s.data).isEmpty) const Text('暂无文件'),
            for (final e in rows(s.data))
              line(
                e['name'],
                () => safe(() async {
                  final pages = rows(
                    await study.api.call('/sources/${e["id"]}/pages'),
                  );
                  await showPage(
                    Scaffold(
                      appBar: AppBar(title: Text(e['name'])),
                      body: ListView.builder(
                        padding: const EdgeInsets.all(18),
                        itemCount: pages.length,
                        itemBuilder: (c, i) => Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            label(
                              '${txt(e["name"]).contains("Java Programming Questions") ? "QUESTION" : "PAGE"} ${pages[i]["number"]}',
                            ),
                            gap,
                            SelectableText(txt(pages[i]['content'])),
                            gap,
                          ],
                        ),
                      ),
                    ),
                  );
                }),
                detail: 'V${e["version"]}',
              ),
          ],
        );
      },
    ),
  );
}

Future<void> examById(int id) async {
  final e = await study.api.call('/exams/$id');
  if (e['subject_id'] != study.sid) {
    if (!study.subjects.any((s) => s['id'] == e['subject_id'])) {
      throw '请先重新添加课程';
    }
    await study.select(e['subject_id']);
  }
  await showPage(Practice(rows(e['answers']), exam: e));
}

class History extends StatelessWidget {
  const History({super.key});
  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(title: const Text('个人记录')),
    body: ListView(
      padding: const EdgeInsets.all(18),
      children: [
        section('Exams', '模拟考试'),
        for (final e in rows(
          study.records['exams'],
        ).where((e) => e['mode'] == 'exam'))
          line(
            'NO.${e["id"]}   ${e["submitted"] == null ? "继续考试" : e["score"] ?? "待评"}',
            () => safe(() => examById(e['id'])),
          ),
        section('Local', '本机作答'),
        for (final e in study.log)
          ExpansionTile(
            title: Text(
              txt(e['question']).split('\n').first,
              maxLines: 2,
              overflow: TextOverflow.ellipsis,
            ),
            subtitle: Text(
              '${e["score"] ?? "未评分"}  /  ${e["local"] == true ? ({'offline': '离线待上传', 'changed': '题目或记录变更 · 仅本机', 'unconfirmed': '未确认 · 请核对历史'}[e['state']] ?? '本机记录') : '已提交'}',
            ),
            children: [
              SelectableText(txt(e['value'])),
              if (e['question_id'] is int) StarButton(e, expanded: true),
            ],
          ),
        section('Records', '历史练习'),
        for (final e in rows(
          study.records['exams'],
        ).where((e) => e['mode'] != 'exam'))
          line(
            'NO.${e["id"]}  /  ${e["score"] ?? "待评"}',
            () => safe(() => examById(e['id'])),
          ),
      ],
    ),
  );
}

class ExamSetup extends StatefulWidget {
  const ExamSetup({super.key});
  @override
  State<ExamSetup> createState() => _ExamSetupState();
}

class _ExamSetupState extends State<ExamSetup> {
  int count = 10, minutes = 30;
  String kind = '', lang = 'both', focus = '';
  bool smart = true, seen = true, busy = false;
  final chapters = <String>{};
  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(title: const Text('模拟考试')),
    body: ListView(
      padding: const EdgeInsets.all(18),
      children: [
        title(study.course!['name']),
        gap,
        const Text('联网组卷和交卷，倒计时以服务器为准。'),
        section('Questions', '$count 题'),
        Slider(
          value: count.toDouble(),
          min: 1,
          max: 100,
          divisions: 99,
          onChanged: (n) => setState(() => count = n.round()),
        ),
        title('$minutes 分钟', 18),
        Slider(
          value: minutes.toDouble(),
          min: 1,
          max: 240,
          divisions: 239,
          onChanged: (n) => setState(() => minutes = n.round()),
        ),
        DropdownButton(
          value: kind,
          items: [
            for (final k in ['', ...kinds.keys])
              DropdownMenuItem(value: k, child: Text(kinds[k] ?? '全部题型')),
          ],
          onChanged: (v) => setState(() => kind = v!),
        ),
        DropdownButton(
          value: lang,
          items: [
            for (final e in {'en': '英文', 'zh': '中文', 'both': '双语'}.entries)
              DropdownMenuItem(value: e.key, child: Text(e.value)),
          ],
          onChanged: (v) => setState(() => lang = v!),
        ),
        DropdownButton(
          value: focus,
          items: [
            for (final e in {
              '': '全科',
              'mistakes': '历史错题',
              'important': '重点',
              'difficult': '难点',
            }.entries)
              DropdownMenuItem(value: e.key, child: Text(e.value)),
          ],
          onChanged: (v) => setState(() => focus = v!),
        ),
        SwitchListTile(
          value: smart,
          title: const Text('智能组卷'),
          onChanged: (v) => setState(() => smart = v),
        ),
        SwitchListTile(
          value: seen,
          title: const Text('包含已做题目'),
          onChanged: (v) => setState(() => seen = v),
        ),
        if (study.qs.isNotEmpty)
          ExpansionTile(
            title: Text(chapters.isEmpty ? '全部章节' : '已选 ${chapters.length} 章'),
            children: [
              for (final e in {
                for (final q in study.qs)
                  txt(q['chapter_id']): txt(q['chapter_title']),
              }.entries)
                CheckboxListTile(
                  title: Text(e.value),
                  value: chapters.contains(e.key),
                  onChanged: (v) => setState(() {
                    if (!chapters.add(e.key)) chapters.remove(e.key);
                  }),
                ),
            ],
          ),
        gap,
        btn(
          busy ? '正在组卷…' : '开始考试',
          busy
              ? null
              : () async {
                  setState(() => busy = true);
                  await safe(() async {
                    final r = await study.api.call('/exams', {
                      'mode': 'exam',
                      'subject_id': study.sid,
                      'minutes': minutes,
                      'count': count,
                      'kind': kind,
                      'language': lang,
                      'focus': focus,
                      'smart': smart,
                      'include_seen': seen,
                      'chapters': chapters.toList(),
                    });
                    if (r['count'] != count) msg('题量不足，实际 ${r["count"]} 题');
                    await examById(r['id']);
                    await study.refresh();
                  });
                  if (mounted) setState(() => busy = false);
                },
        ),
      ],
    ),
  );
}
