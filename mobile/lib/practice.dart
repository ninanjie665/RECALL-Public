part of 'main.dart';

class Picker extends StatefulWidget {
  final String mode;
  const Picker(this.mode, {super.key});
  @override
  State<Picker> createState() => _PickerState();
}

class _PickerState extends State<Picker> {
  String chapter = '', kind = '', query = '', filter = '全部';
  bool train = true, random = false, shuffle = false;
  int? count;

  void start(List<J> pool, {int? at}) {
    final list = [...pool];
    if (random && at == null) {
      list.shuffle();
      if (count != null && list.length > count!) list.length = count!;
    }
    showPage(
      Practice(
        list,
        initialIndex: at ?? 0,
        train: train,
        shuffle: shuffle,
        quick: random && at == null && count != null,
      ),
    ).then((_) {
      if (mounted) setState(() {});
    });
  }

  @override
  void initState() {
    super.initState();
  }

  @override
  Widget build(BuildContext context) {
    final history = study.mistakeIds;
    final collection = widget.mode == '错题集' || widget.mode == '我的收藏';
    final all = study.qs
        .where(
          (q) => switch (widget.mode) {
            '全科刷题' => true,
            '我的收藏' => study.favorite(q),
            '错题集' => history.contains(study.questionId(q)),
            _ => subjective(q) == (widget.mode == '主观题'),
          },
        )
        .toList();
    if (!all.any(
      (q) => txt(q['chapter_id'] ?? q['chapter_title']) == chapter,
    )) {
      chapter = '';
    }
    if (!all.any((q) => q['kind'] == kind)) kind = '';
    final results = study.results;
    final pool = all.where((q) {
      final v = results['${q["id"]}'];
      return (chapter == '' ||
              txt(q['chapter_id'] ?? q['chapter_title']) == chapter) &&
          (kind == '' || q['kind'] == kind) &&
          norm(
            '${q["question"]} ${q["options"]} ${q["terms"]}',
          ).contains(norm(query)) &&
          switch (filter) {
            '未做' => !results.containsKey('${q["id"]}'),
            '待巩固' => v != null && v < 10,
            '我的收藏' => study.favorite(q),
            '历史错题' => history.contains(q['id']),
            _ => true,
          };
    }).toList();
    final controls = <Widget>[
      TextField(
        decoration: const InputDecoration(
          hintText: '搜索题干、术语、选项',
          prefixIcon: Icon(Icons.search),
        ),
        onChanged: (v) => setState(() => query = v),
      ),
      DropdownButton<String>(
        isExpanded: true,
        value:
            all.any(
              (q) => txt(q['chapter_id'] ?? q['chapter_title']) == chapter,
            )
            ? chapter
            : '',
        items: [
          const DropdownMenuItem(value: '', child: Text('全部章节')),
          for (final c in {
            for (final q in all)
              if (txt(q['chapter_id'] ?? q['chapter_title']).isNotEmpty)
                txt(q['chapter_id'] ?? q['chapter_title']): txt(
                  q['chapter_title'] ?? q['chapter_id'],
                ),
          }.entries)
            DropdownMenuItem(
              value: c.key,
              child: Text(c.value, overflow: TextOverflow.ellipsis),
            ),
        ],
        onChanged: (v) => setState(() => chapter = v!),
      ),
      Wrap(
        spacing: 6,
        children: [
          for (final k in ['', ...all.map((e) => e['kind'] as String).toSet()])
            ChoiceChip(
              label: Text(kinds[k] ?? '全部题型'),
              selected: k == kind,
              onSelected: (_) => setState(() => kind = k),
            ),
        ],
      ),
      gap,
      Wrap(
        spacing: 6,
        children: [
          for (final f
              in collection
                  ? ['全部', '待巩固', '我的收藏']
                  : ['全部', '未做', '待巩固', '历史错题', '我的收藏'])
            ChoiceChip(
              label: Text(f),
              selected: f == filter,
              onSelected: (_) => setState(() => filter = f),
            ),
        ],
      ),
      gap,
      Row(
        children: [
          for (final t in [true, false])
            Expanded(
              child: btn(
                t ? '训练模式' : '做题模式',
                () => setState(() => train = t),
                color: train == t ? lime : chip,
              ),
            ),
        ],
      ),
      gap,
      SwitchListTile(
        title: Text(random ? '随机抽题' : '顺序刷题'),
        subtitle: Text(random ? '随机抽取，不重复' : '按题库顺序，练完当前范围全部题目'),
        value: random,
        onChanged: (v) => setState(() => random = v),
      ),
      if (random)
        Wrap(
          spacing: 6,
          children: [
            for (final n in <int?>[null, 5, 10, 20, 50, 100])
              ChoiceChip(
                label: Text(n == null ? '全部' : '$n 题'),
                selected: count == n,
                onSelected: (_) => setState(() => count = n),
              ),
          ],
        ),
      SwitchListTile(
        title: const Text('打乱选项'),
        value: shuffle,
        onChanged: (v) => setState(() => shuffle = v),
      ),
    ];
    return Scaffold(
      appBar: AppBar(title: Text(widget.mode)),
      body: CustomScrollView(
        slivers: [
          SliverPadding(
            padding: const EdgeInsets.all(18),
            sliver: SliverList.list(
              children: [
                Row(
                  children: [
                    Expanded(child: label('// ${study.course?["english"]}')),
                    cut(
                      Container(
                        color: lime,
                        padding: const EdgeInsets.symmetric(
                          horizontal: 12,
                          vertical: 4,
                        ),
                        child: Text(
                          pool.length.toString().padLeft(3, '0'),
                          style: bold,
                        ),
                      ),
                    ),
                  ],
                ),
                if (widget.mode == '我的收藏' && pool.isEmpty)
                  const Padding(
                    padding: EdgeInsets.only(top: 12),
                    child: Text('当前范围暂无收藏。点击题目右侧的星标即可收藏。'),
                  ),
                gap,
                if (collection)
                  ExpansionTile(
                    tilePadding: EdgeInsets.zero,
                    title: const Text('筛选与练习设置', style: bold),
                    children: controls,
                  )
                else
                  ...controls,
                if (pool.isEmpty)
                  Text(
                    widget.mode == '错题集' && all.isEmpty
                        ? '本课程暂无错题。答错或部分得分的题目会出现在这里。'
                        : widget.mode == '我的收藏'
                        ? ''
                        : '暂无匹配题目，试试其他章节或筛选条件。',
                  )
                else ...[
                  label('// ${pool.length} QUESTIONS'),
                  gap,
                  const Text('点题目可从该题开始，保留完整顺序题卡。'),
                ],
              ],
            ),
          ),
          SliverPadding(
            padding: const EdgeInsets.symmetric(horizontal: 18),
            sliver: SliverList.builder(
              itemCount: pool.length,
              itemBuilder: (_, i) => line(
                txt(pool[i]['question']).split('\n').first,
                () => start(pool, at: i),
                leading: cut(
                  Container(
                    width: 42,
                    height: 40,
                    alignment: Alignment.center,
                    color: study.favorite(pool[i]) ? lime : chip,
                    child: Text('${i + 1}', style: bold),
                  ),
                ),
                end: StarButton(
                  pool[i],
                  changed: () => setState(() {
                    if (collection) {
                      chapter = '';
                      kind = '';
                    }
                  }),
                ),
                detail: isJavaAnswer(ref(pool[i]))
                    ? '编程题  /  ${pool[i]["chapter_title"]}'
                    : kinds[pool[i]['kind']],
              ),
            ),
          ),
        ],
      ),
      bottomNavigationBar: SafeArea(
        minimum: const EdgeInsets.all(12),
        child: btn(
          '${random ? "随机练习" : "顺序刷题"}  /  ${random && count != null ? math.min(pool.length, count!) : pool.length} 题',
          pool.isEmpty ? null : () => start(pool),
          icon: Icons.arrow_forward,
        ),
      ),
    );
  }
}

Widget questionPaper(J question, Widget body) =>
    subjective(question) ? body : ground(body, practice: true);

class Practice extends StatefulWidget {
  final List<J> items;
  final J? restore, exam;
  final bool train, shuffle, quick;
  final int initialIndex;
  const Practice(
    this.items, {
    this.quick = false,
    this.initialIndex = 0,
    this.train = true,
    this.shuffle = false,
    this.restore,
    this.exam,
    super.key,
  });
  @override
  State<Practice> createState() => _PracticeState();
}

class _PracticeState extends State<Practice> with WidgetsBindingObserver {
  final int originalSid = study.sid;
  late List<J> items;
  late bool train;
  int index = 0, term = 0, remain = 0;
  bool busy = false, translated = false, overview = false;
  Timer? auto, ticker, debounce;
  late J answers, orders;
  J? exam;
  final input = TextEditingController();
  J get q => items[index];
  String get key => q['id'].toString();
  J get a => answers.putIfAbsent(key, () => <String, dynamic>{'value': ''});
  String get value => a['value'] ?? '';
  bool get test => exam != null;
  bool get closed => test && exam!['submitted'] != null;
  bool get done => closed || a['done'] == true;
  bool get help => done || train && !test;
  String get slot => widget.quick ? 'quick$originalSid' : 'round$originalSid';
  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
    items = widget.items;
    exam = widget.exam;
    final r = widget.restore;
    index = r?['index'] ?? widget.initialIndex;
    answers = r?['answers'] ?? {};
    train = r?['train'] ?? widget.train;
    orders = r?['orders'] ?? {};
    for (final e in items) {
      final id = e['id'].toString();
      if (test) {
        answers[id] = <String, dynamic>{
          'value': e['value'] ?? '',
          'marked': e['marked'] == true,
          'score': e['grade']?['score'],
          'feedback': e,
        };
      }
      if (orders[id] == null) {
        final order = List.generate(strings(e['options']).length, (i) => i);
        if (widget.shuffle && e['terms'] == null) order.shuffle();
        orders[id] = order;
      }
    }
    if (test && !closed) {
      final draft = study.local['draft${exam!["id"]}'];
      if (draft is J) answers.addAll(draft);
    }
    input.text = value;
    if (!test) {
      safe(cache);
    } else if (!closed && exam!['deadline'] != null) {
      final end = DateTime.parse(
        exam!['deadline'],
      ).difference(DateTime.parse(exam!['server_time'])).inSeconds;
      final clock = Stopwatch()..start();
      remain = end;
      ticker = Timer.periodic(const Duration(seconds: 1), (t) {
        if (!mounted) return;
        setState(() => remain = math.max(0, end - clock.elapsed.inSeconds));
        if (remain == 0 && !busy) {
          t.cancel();
          finish(true);
        }
      });
    }
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    if (state == AppLifecycleState.paused && !closed) {
      if (test) {
        safe(saveDraft);
      } else {
        safe(cache);
      }
    }
  }

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
    ticker?.cancel();
    auto?.cancel();
    debounce?.cancel();
    input.dispose();
    super.dispose();
  }

  Future<void> cache() async {
    if (test || study.user.isEmpty || study.sid != originalSid) return;
    study.local[slot] = {
      'version': study.pack['revision'] ?? study.pack['date'],
      'index': index,
      'ids': items.map((q) => q['id']).toList(),
      'answers': answers,
      'orders': orders,
      'train': train,
    };
    await study.save();
  }

  J draft(J e) {
    final d = answers['${e["id"]}'];
    return {
      'id': e['id'],
      'value': d?['value'] ?? '',
      'marked': d?['marked'] == true,
    };
  }

  Future<void> saveDraft() async {
    if (!test || closed) return;
    final data = draft(q);
    await study.api.call('/exams/${exam!["id"]}', data, 'PUT');
  }

  void changed(String v) {
    if (done || busy) return;
    setState(() => a['value'] = v);
    if (test) {
      study.local['draft${exam!["id"]}'] = answers;
      safe(study.save);
    }
    debounce?.cancel();
    if (test) {
      debounce = Timer(
        const Duration(milliseconds: 550),
        () => safe(saveDraft),
      );
    } else {
      safe(cache);
    }
  }

  void move(int i) {
    if (busy || i < 0 || i >= items.length) return;
    auto?.cancel();
    debounce?.cancel();
    if (test && !closed) safe(saveDraft);
    FocusScope.of(context).unfocus();
    setState(() {
      index = i;
      overview = false;
      term = 0;
      translated = false;
      input.text = value;
    });
    if (!test) safe(cache);
  }

  Future<void> submit() async {
    if (busy || done || test || value.trim().isEmpty) return;
    if (q['language'] == 'en' && RegExp('[\u3400-\u9fff]').hasMatch(value)) {
      msg('英文题请使用英文作答');
      return;
    }
    if (q['terms'] != null && value.contains('-')) {
      msg('请完成配对');
      return;
    }
    final answer = a, item = q, attempt = value;
    final localScore = score(item, attempt);
    final entry = <String, dynamic>{
      'subject_id': study.sid,
      'question_id': item['id'],
      'question': item['question'],
      'score': localScore,
      'value': attempt,
      'local': true,
      'at': DateTime.now().toIso8601String(),
      'state': study.online ? 'unconfirmed' : 'offline',
      'content': signatureOf(item),
      'previous': study.records['results']?[key],
    };
    final log = [entry, ...study.log];
    study.local['log'] = log;
    final results = study.local.putIfAbsent(
      'results',
      () => <String, dynamic>{},
    );
    if (localScore != null) results[key] = localScore;
    setState(() {
      answer['at'] = entry['at'];
      answer['done'] = true;
      answer['score'] = localScore;
      answer['local'] = true;
      busy = true;
    });
    try {
      await cache();
      if (study.online) {
        final f = await study.api.call('/practice/${item["id"]}', {
          'value': attempt,
        });
        final n = f['grade']?['score'];
        entry['state'] = 'confirmed';
        entry['local'] = false;
        entry['score'] = n;
        answer['feedback'] = f;
        answer['local'] = false;
        answer['score'] = n;
        if (n != null) results[key] = n;
        await cache();
      }
    } on Fault catch (e) {
      msg(e);
    } on IOException {
      study.online = false;
    } on TimeoutException {
      msg('提交状态未知，已保留本机记录');
    } catch (e) {
      msg(e);
    } finally {
      if (mounted) setState(() => busy = false);
    }
    if (mounted &&
        answer['score'] == 10 &&
        study.local['auto'] == true &&
        index + 1 < items.length &&
        !MediaQuery.accessibleNavigationOf(context)) {
      auto = Timer(const Duration(milliseconds: 1100), () {
        if (mounted && ModalRoute.of(context)?.isCurrent == true && !overview) {
          move(index + 1);
        }
      });
    }
  }

  Future<void> finish([bool timeout = false]) async {
    if (busy) return;
    auto?.cancel();
    if (!test || closed) {
      setState(() => overview = true);
      return;
    }
    if (!timeout &&
        !await confirm(
          context,
          '提交试卷',
          '还有 ${items.where((e) => txt(draft(e)["value"]).isEmpty).length} 题未答，确认交卷？',
        )) {
      return;
    }
    if (!mounted || busy) return;
    setState(() => busy = true);
    debounce?.cancel();
    await safe(() async {
      final id = exam!['id'];
      final e = await study.api.call(
        '/exams/$id/submit',
        items.map(draft).toList(),
      );
      final missed = study.mistakeIds;
      for (final answer in rows(e['answers'])) {
        if (txt(answer['value']).trim().isNotEmpty &&
            (answer['grade']?['score'] ?? 10) < 10) {
          missed.add(study.questionId(answer));
        }
      }
      study.local['missed'] = missed.toList();
      study.local.remove('draft$id');
      await study.save();
      if (!mounted) return;
      Navigator.pushReplacement(
        context,
        MaterialPageRoute(
          builder: (_) => Practice(rows(e['answers']), exam: e),
        ),
      );
    });
    if (mounted) setState(() => busy = false);
  }

  Color tile(J e) {
    final d = answers['${e["id"]}'];
    if (txt(d?['value']).trim().isEmpty) return chip;
    if (d?['score'] != null) {
      return d['score'] == 10
          ? good
          : d['score'] == 0
          ? bad
          : partial;
    }
    if (txt(d?['value']).isNotEmpty) return closed ? partial : ink;
    return chip;
  }

  Widget grid() => Wrap(
    spacing: 6,
    runSpacing: 6,
    children: [
      for (final (i, e) in items.indexed)
        Container(
          padding: const EdgeInsets.all(2),
          decoration: BoxDecoration(
            border: Border.all(
              width: 2,
              color: index == i ? ink : Colors.transparent,
            ),
          ),
          child: btn(
            '${i + 1}${answers["${e["id"]}"]?["marked"] == true ? "*" : ""}',
            () => move(i),
            color: i == index && !done ? lime : tile(e),
          ),
        ),
    ],
  );
  void card() {
    auto?.cancel();
    showModalBottomSheet(
      context: context,
      isScrollControlled: true,
      useSafeArea: true,
      builder: (c) => SafeArea(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(18),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              title('答题卡'),
              gap,
              Wrap(
                spacing: 6,
                runSpacing: 6,
                children: [
                  for (final (i, e) in items.indexed)
                    btn(
                      '${i + 1}${answers["${e["id"]}"]?["marked"] == true ? "*" : ""}',
                      () {
                        Navigator.pop(c);
                        move(i);
                      },
                      color: i == index && !done ? lime : tile(e),
                    ),
                ],
              ),
              gap,
              Text(
                closed ? '绿 正确 / 红 错误 / 黄 部分或待评 / 灰 未答' : '* 待检查  /  点击题号跳转',
              ),
            ],
          ),
        ),
      ),
    );
  }

  Future<void> translate() async {
    auto?.cancel();
    if (translated) {
      setState(() => translated = false);
      return;
    }
    if (q['match_zh'] != null) {
      setState(() => translated = true);
      return;
    }
    final id = q['question_id'] ?? q['id'];
    final attempt = a['feedback']?['id'];
    final name = 'tr${id}_${attempt != null ? "full" : "stem"}';
    setState(() => busy = true);
    await safe(() async {
      final t =
          study.local[name] ??
          await study.api.call(
            '/study/translation/$id?training=true${attempt == null ? "" : "&attempt=$attempt"}',
            {},
          );
      study.local[name] = t;
      a['tr'] = t;
      await study.save();
      translated = true;
    });
    if (mounted) setState(() => busy = false);
  }

  Widget options(List<String> opts, J? tr) {
    final multi = q['kind'] == 'multiple';
    final terms = strings(q['terms']);
    final picks = value.split('\n').where((s) => s.isNotEmpty).toSet();
    final pairs = (value.isEmpty ? '-' * terms.length : value).split('');
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        if (terms.isNotEmpty) ...[
          for (final (i, t) in terms.indexed)
            Padding(
              padding: const EdgeInsets.only(bottom: 6),
              child: btn(
                '${pairs[i]}   $t',
                () => setState(() => term = i),
                color: i == term ? lime : chip,
              ),
            ),
          if (!done)
            TextButton(onPressed: () => changed(''), child: const Text('清空配对')),
        ],
        for (final (n, i) in (orders[key] as List).cast<int>().indexed)
          Builder(
            builder: (c) {
              final opt = opts[i], letter = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'[n];
              final picked = terms.isNotEmpty
                  ? pairs[term] == letter
                  : picks.contains(opt);
              final correct = terms.isNotEmpty
                  ? txt(q['standard_answer']).split('').elementAtOrNull(term) ==
                        letter
                  : txt(q['standard_answer']).split('\n').contains(opt);
              final zh = strings(tr?['options']).elementAtOrNull(i);
              return Material(
                color: done && correct
                    ? good
                    : picked
                    ? (done && ref(q).isNotEmpty ? bad : lime)
                    : paper,
                child: InkWell(
                  onTap: done || busy
                      ? null
                      : () {
                          if (terms.isNotEmpty) {
                            final old = pairs.indexOf(letter);
                            if (old >= 0) pairs[old] = '-';
                            pairs[term] = picked ? '-' : letter;
                            changed(pairs.join());
                            final next = pairs.indexOf('-');
                            if (next >= 0) setState(() => term = next);
                          } else if (multi) {
                            if (!picks.add(opt)) picks.remove(opt);
                            changed(picks.join('\n'));
                          } else {
                            changed(opt);
                            if (!test) submit();
                          }
                        },
                  child: Container(
                    constraints: const BoxConstraints(minHeight: 62),
                    padding: const EdgeInsets.all(12),
                    decoration: const BoxDecoration(
                      border: Border(
                        bottom: BorderSide(color: Color(0xffd4d8cd)),
                      ),
                    ),
                    child: Row(
                      children: [
                        cut(
                          Container(
                            width: 34,
                            height: 34,
                            color: picked ? ink : chip,
                            alignment: Alignment.center,
                            child: Text(
                              letter,
                              style: bold.copyWith(
                                color: picked ? Colors.white : ink,
                              ),
                            ),
                          ),
                        ),
                        const SizedBox(width: 12),
                        Expanded(
                          child: Text(
                            '$opt${zh == null ? "" : "\n$zh"}',
                            style: const TextStyle(
                              fontFamily: readingFace,
                              fontSize: 16,
                              height: 1.5,
                              fontWeight: FontWeight.w600,
                            ),
                          ),
                        ),
                      ],
                    ),
                  ),
                ),
              );
            },
          ),
      ],
    );
  }

  Widget sheet() {
    final wrong = items
        .where(
          (e) =>
              txt(answers['${e["id"]}']?['value']).trim().isNotEmpty &&
              (answers['${e["id"]}']?['score'] ?? 10) < 10,
        )
        .toList();
    final correct = items
        .where((e) => answers['${e["id"]}']?['score'] == 10)
        .length;
    return ListView(
      padding: const EdgeInsets.all(18),
      children: [
        section(
          'Results',
          closed ? '考试成绩  ${exam!["score"] ?? "待评分"}' : '本轮结果',
        ),
        Text('全对 $correct   /   待巩固 ${wrong.length}   /   共 ${items.length} 题'),
        gap,
        grid(),
        gap,
        if (wrong.isNotEmpty)
          btn(
            '再练本轮错题',
            () => Navigator.pushReplacement(
              context,
              MaterialPageRoute(
                builder: (_) => Practice(
                  wrong
                      .map(
                        (e) => <String, dynamic>{
                          ...e,
                          'id': e['question_id'] ?? e['id'],
                        },
                      )
                      .toList(),
                ),
              ),
            ),
          ),
        gap,
        btn('查看答案', () => move(0), color: chip),
        gap,
        btn('结束并返回', () async {
          if (!test) {
            study.local.remove(slot);
            await study.save();
          }
          if (mounted) Navigator.pop(context);
        }, color: ink),
      ],
    );
  }

  @override
  Widget build(BuildContext context) {
    final f = <String, dynamic>{...q, ...?a['feedback'] as J?};
    final tr = translated ? (q['match_zh'] ?? a['tr']) as J? : null;
    final optionsList = strings(q['options']);
    final showRef = done || train && !test && subjective(q);
    final stem = txt(q['question']);
    final parts = stem.split(RegExp('_{3,}'));
    final inline = q['kind'] == 'blank' && parts.length == 2;
    final programming =
        subjective(q) &&
        (isJavaAnswer(ref(q)) || study.course?['english'] == 'Java');
    final field = TextField(
      style: programming
          ? const TextStyle(fontFamily: 'monospace', fontSize: 14, height: 1.55)
          : null,
      autocorrect: !programming,
      enableSuggestions: !programming,
      smartQuotesType: programming ? SmartQuotesType.disabled : null,
      smartDashesType: programming ? SmartDashesType.disabled : null,
      controller: input,
      onChanged: changed,
      readOnly: done || busy,
      maxLines: inline
          ? 1
          : programming
          ? 12
          : 6,
      decoration: InputDecoration(
        hintText: q['language'] == 'en' ? 'Answer in English' : '输入答案',
        isDense: inline,
      ),
      onSubmitted: (_) {
        if (!test) submit();
      },
    );
    final n = a['score'];
    return Scaffold(
      appBar: AppBar(
        title: Text(
          test
              ? closed
                    ? '考试结果  ${exam!["score"] ?? "待评分"}'
                    : '模拟考试   ${remain ~/ 60}:${(remain % 60).toString().padLeft(2, "0")}'
              : '${train ? "训练" : "做题"}模式',
        ),
        actions: [
          TextButton(
            onPressed: busy ? null : () => finish(),
            child: Text(test && !closed ? '交卷' : '本轮结果'),
          ),
        ],
      ),
      body: overview
          ? sheet()
          : questionPaper(
              q,
              ListView(
                key: ValueKey(index),
                padding: const EdgeInsets.all(18),
                children: [
                  questionMeter(
                    index + 1,
                    items.length,
                    txt(q['chapter_title']),
                    programming ? '编程题' : txt(kinds[q['kind']]),
                  ),
                  gap,
                  Wrap(
                    alignment: WrapAlignment.spaceBetween,
                    crossAxisAlignment: WrapCrossAlignment.center,
                    spacing: 6,
                    runSpacing: 6,
                    children: [
                      StarButton(q, expanded: true),
                      if (help && q['language'] == 'en')
                        TextButton(
                          onPressed: busy ? null : translate,
                          child: Text(translated ? '隐藏翻译' : '显示翻译'),
                        ),
                      if (help && q['point_id'] != null)
                        btn('AI 复习助手', () {
                          auto?.cancel();
                          assistant(context, q, value);
                        }, icon: Icons.auto_awesome),
                    ],
                  ),
                  gap,
                  if (inline)
                    Text.rich(
                      TextSpan(
                        style: bold.copyWith(
                          fontFamily: readingFace,
                          fontSize: 19,
                          height: 1.65,
                        ),
                        children: [
                          TextSpan(text: parts[0]),
                          WidgetSpan(
                            alignment: PlaceholderAlignment.middle,
                            child: SizedBox(width: 180, child: field),
                          ),
                          TextSpan(text: parts[1]),
                        ],
                      ),
                    )
                  else
                    promptText(stem),
                  if (tr != null) Text(txt(tr['question'])),
                  gap,
                  if (optionsList.isNotEmpty)
                    options(optionsList, tr)
                  else if (!inline && !(train && !test && subjective(q)))
                    field,
                  if (!test &&
                      !showRef &&
                      (!['choice', 'boolean'].contains(q['kind']) ||
                          optionsList.isEmpty)) ...[
                    gap,
                    btn(
                      '提交答案',
                      busy || value.trim().isEmpty ? null : submit,
                      color: ink,
                    ),
                  ],
                  if (test && !closed)
                    CheckboxListTile(
                      value: a['marked'] == true,
                      onChanged: (v) {
                        setState(() => a['marked'] = v);
                        safe(saveDraft);
                      },
                      title: const Text('标记待检查'),
                    ),
                  if (busy) const LinearProgressIndicator(),
                  if (done) ...[
                    gap,
                    Container(
                      padding: const EdgeInsets.all(14),
                      color: tile(q) == ink ? chip : tile(q),
                      child: Text(
                        value.isEmpty
                            ? '未作答'
                            : n == null
                            ? ref(f).isEmpty
                                  ? '暂无参考答案 · 不计分'
                                  : '待评分 · 对照原文'
                            : n == 10
                            ? '✓ 回答正确'
                            : n == 0
                            ? '× 回答错误'
                            : '部分得分  $n / 10',
                        style: bold,
                      ),
                    ),
                    if (a['local'] == true)
                      const Text(
                        '本机结果 · 尚未确认上传',
                        style: TextStyle(color: muted),
                      ),
                    gap,
                    if (programming && value.isNotEmpty) ...[
                      title('你的答案', 16),
                      referenceText(value),
                    ] else
                      Text('你的答案  ${value.isEmpty ? "未作答" : value}'),
                  ],
                  if (showRef) ...[
                    section(
                      'Reference',
                      f['origin'] == 'inferred'
                          ? 'AI 参考答案'
                          : txt(f['original_excerpt']).isNotEmpty
                          ? '资料原文'
                          : '参考答案',
                    ),
                    gap,
                    referenceText(ref(f)),
                    for (final e in {
                      '答案翻译': tr?['answer'],
                      f['origin'] == 'inferred' ? 'AI 解析' : '原始解析':
                          f['explanation'],
                      '解析翻译': tr?['explanation'],
                      'AI 补充': tr?['supplement'],
                      '记忆点': f['memory_points'],
                      '关键词': f['essential_keywords'],
                      '评分细则': f['scoring_rubric'],
                      '易错点': f['common_mistakes'],
                      '评分依据': f['grade']?['reasons'],
                      '遗漏项': f['grade']?['missing'],
                      '建议': f['grade']?['suggestion'],
                    }.entries)
                      if (txt(e.value).isNotEmpty) ...[
                        gap,
                        Text(e.key, style: bold),
                        SelectableText(txt(e.value)),
                      ],
                    gap,
                    Text(
                      txt(f['source_reference']),
                      style: const TextStyle(color: muted, fontSize: 12),
                    ),
                    if (!test && done)
                      TextButton(
                        onPressed: busy
                            ? null
                            : () {
                                auto?.cancel();
                                setState(() {
                                  answers.remove(key);
                                  input.clear();
                                  term = 0;
                                  translated = false;
                                });
                                safe(cache);
                              },
                        child: const Text('重新作答'),
                      ),
                  ],
                  gap,
                ],
              ),
            ),
      bottomNavigationBar: overview
          ? null
          : SafeArea(
              minimum: const EdgeInsets.all(10),
              child: Row(
                children: [
                  Expanded(
                    child: btn(
                      '上一题',
                      busy || index == 0 ? null : () => move(index - 1),
                      color: chip,
                    ),
                  ),
                  const SizedBox(width: 6),
                  btn('题卡', busy ? null : card, color: chip),
                  if (!test)
                    IconButton(
                      onPressed: busy
                          ? null
                          : () {
                              final remaining =
                                  List.generate(items.length, (i) => i)
                                      .where(
                                        (i) =>
                                            i != index &&
                                            answers['${items[i]["id"]}']?['done'] !=
                                                true,
                                      )
                                      .toList()
                                    ..shuffle();
                              if (remaining.isEmpty) {
                                msg('本轮没有其他未答题');
                                return;
                              }
                              answers.remove('${items[remaining.first]["id"]}');
                              move(remaining.first);
                            },
                      tooltip: '随机换题',
                      icon: const Icon(Icons.shuffle),
                    ),
                  const SizedBox(width: 6),
                  Expanded(
                    child: btn(
                      index + 1 == items.length
                          ? test && !closed
                                ? '交卷'
                                : '结果'
                          : '下一题',
                      busy
                          ? null
                          : () {
                              if (index + 1 < items.length) {
                                move(index + 1);
                              } else {
                                finish();
                              }
                            },
                    ),
                  ),
                ],
              ),
            ),
    );
  }
}
