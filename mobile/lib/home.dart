part of 'main.dart';

class Home extends StatefulWidget {
  const Home({super.key});
  @override
  State<Home> createState() => _HomeState();
}

class _HomeState extends State<Home> {
  int tab = 0;
  bool busy = false;
  final s = study;
  Future<void> run(Future<void> Function() task) async {
    if (busy) return;
    setState(() => busy = true);
    await safe(task);
    if (mounted) setState(() => busy = false);
  }

  Future<void> open(String mode) async {
    if (s.course == null) {
      await catalog();
      return;
    }
    if (mode == '模拟考试') {
      await s.ready();
      await showPage(const ExamSetup());
      return;
    }
    if (mode == '原始资料') {
      await showPage(const Sources());
      return;
    }
    if (mode == '下载') {
      await s.download();
      msg('已下载 ${s.qs.length} 道题及知识点');
      return;
    }
    await s.ready();
    final saved = s.local['round${s.sid}'] ?? s.local['quick${s.sid}'];
    final scores = s.results;
    final wrong = s.qs.where((q) => (scores['${q["id"]}'] ?? 10) < 10).toList();
    if (mode == '知识点') {
      await showPage(const Reader());
      return;
    }
    if (mode == '考前速览') {
      await showPage(Preview(wrong));
      return;
    }
    if (mode == '继续刷题' && saved != null) {
      final ids = saved['ids'] as List;
      final byId = {for (final q in s.qs) q['id']: q};
      if (ids.every(byId.containsKey) &&
          saved['version'] == (s.pack['revision'] ?? s.pack['date'])) {
        await showPage(
          Practice(
            ids.map((id) => byId[id]!).toList(),
            restore: saved,
            quick: identical(saved, s.local['quick${s.sid}']),
          ),
        );
        return;
      }
      throw '题库已更新，请重新开刷';
    }
    if (mode == '快速 5 题' || mode == '只练错题' || mode == '继续刷题') {
      final qs = mode == '只练错题'
          ? wrong
          : s.qs.where((q) => !subjective(q) && q['kind'] != 'other').toList();
      if (qs.isEmpty && mode != '只练错题') {
        qs.addAll(s.qs.where(subjective));
      }
      if (qs.isEmpty) {
        throw mode == '只练错题' ? '暂无待巩固题目，历史错题可在刷题页查看' : '本课程暂无可练习的题目';
      }
      if (mode != '只练错题') qs.shuffle();
      await showPage(
        Practice(mode == '只练错题' ? qs : qs.take(5).toList(), quick: true),
      );
      return;
    }
    if (mode == '错题集' && s.online) await s.reloadHistory();
    if (mode == '我的收藏' && s.online) await s.syncStars();
    await showPage(Picker(mode));
  }

  Future<void> catalog() async {
    final items = rows(await s.api.call('/catalog'));
    if (!mounted) return;
    final chosen = await showModalBottomSheet<J>(
      context: context,
      builder: (c) => SafeArea(
        child: ListView(
          shrinkWrap: true,
          padding: const EdgeInsets.all(20),
          children: [
            title('我的课程'),
            gap,
            for (final e in items)
              line(
                e['name'],
                () => Navigator.pop(c, e),
                detail: e['english'],
                end: Text(
                  s.subjects.any((v) => v['id'] == e['id']) ? '移除' : '＋ 添加',
                ),
              ),
            if (items.isEmpty) const Text('暂无可添加的课程'),
          ],
        ),
      ),
    );
    if (chosen == null || !mounted) return;
    final add = !s.subjects.any((v) => v['id'] == chosen['id']);
    if (!add && !await confirm(context, '移除课程', '将清除本机题包，保留历史记录。')) return;
    await s.api.call(
      '/subjects/${chosen["id"]}/enrollment?added=$add',
      null,
      'PUT',
    );
    await s.refresh();
  }

  Widget home() {
    final current = s.course;
    final recent =
        current != null &&
        (s.local['round${s.sid}'] ?? s.local['quick${s.sid}']) != null;
    final wrong = (s.results.values.whereType<num>().where(
      (v) => v < 10,
    )).length;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        label('// REVIEW OVERVIEW'),
        const FittedBox(
          alignment: Alignment.centerLeft,
          fit: BoxFit.scaleDown,
          child: Text(
            'READY TO RE:CALL?',
            style: TextStyle(
              fontFamily: 'Saira',
              fontWeight: FontWeight.w800,
              fontVariations: [
                FontVariation('wdth', 125),
                FontVariation('wght', 850),
              ],
              letterSpacing: -1.53,
              fontSize: 34,
              color: ink,
              height: 1.4,
            ),
          ),
        ),
        Text(
          '欢迎，${s.user["nickname"] ?? s.user["username"]}',
          style: bold.copyWith(fontSize: 18),
        ),
        gap,
        Container(
          decoration: const BoxDecoration(
            border: Border.symmetric(horizontal: BorderSide(color: chip)),
          ),
          padding: const EdgeInsets.symmetric(vertical: 11),
          child: Row(
            children: [
              for (final item in [
                ('已做题目', s.results.length),
                ('待巩固', wrong),
                ('我的记忆', s.notes.length),
              ])
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      label(item.$1),
                      Text(
                        item.$2.toString(),
                        style: bold.copyWith(
                          fontFamily: 'Saira',
                          fontWeight: FontWeight.w900,
                          fontSize: 25,
                          fontVariations: const [FontVariation('wdth', 115)],
                          height: 1.2,
                        ),
                      ),
                    ],
                  ),
                ),
              Icon(
                s.online ? Icons.cloud_done_outlined : Icons.cloud_off_outlined,
                size: 19,
                semanticLabel: s.online ? '在线' : '离线',
              ),
            ],
          ),
        ),
        if (current != null) ...[
          gap,
          Row(
            children: [
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    label('// ${current["english"]}'),
                    Text(
                      current['name'],
                      style: bold,
                      maxLines: 2,
                      overflow: TextOverflow.ellipsis,
                    ),
                  ],
                ),
              ),
              const SizedBox(width: 8),
              btn(
                recent ? '继续刷题' : '快速 5 题',
                () => run(() => open(recent ? '继续刷题' : '快速 5 题')),
                icon: Icons.arrow_forward,
              ),
            ],
          ),
        ],
        const SizedBox(height: 18),
        Row(
          children: [
            Expanded(child: label('// MY COURSES   ${s.subjects.length}')),
            btn('添加课程', () => run(catalog), icon: Icons.add, color: chip),
          ],
        ),
        gap,
        for (final e in s.subjects) courseCard(e),
        if (current == null) const Text('还没有个人课程。点击上方「添加课程」选择要复习的科目。'),
        if (current != null)
          Row(
            children: [
              for (final name in ['错题集', '我的收藏', '考前速览'])
                Expanded(
                  child: Padding(
                    padding: const EdgeInsets.only(right: 6),
                    child: btn(name, () => run(() => open(name)), color: chip),
                  ),
                ),
            ],
          ),
      ],
    );
  }

  Widget courseCard(J e) {
    final stats = rows(
      s.records['subjects'],
    ).where((a) => a['id'] == e['id']).firstOrNull;
    return Padding(
      padding: const EdgeInsets.only(bottom: 12),
      child: cut(
        Material(
          color: e['id'] == s.sid ? const Color(0xffe5e7df) : paper,
          shape: Border(
            top: BorderSide(width: 2, color: e['id'] == s.sid ? ink : chip),
          ),
          child: InkWell(
            onTap: () => run(() async {
              await s.select(e['id']);
              tab = 1;
            }),
            child: Padding(
              padding: const EdgeInsets.fromLTRB(14, 12, 10, 12),
              child: Row(
                children: [
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Wrap(
                          crossAxisAlignment: WrapCrossAlignment.center,
                          spacing: 8,
                          children: [
                            Text(
                              e['id'].toString().padLeft(2, '0'),
                              style: TextStyle(
                                fontFamily: 'Saira',
                                fontSize: 27,
                                fontVariations: wide,
                                height: 1.1,
                                fontWeight: FontWeight.w900,
                                foreground: Paint()
                                  ..style = PaintingStyle.stroke
                                  ..strokeWidth = 1.1
                                  ..color = ink,
                              ),
                            ),
                            label(
                              {
                                    "zh": "中文作答",
                                    "en": "英文作答",
                                    "both": "双语辅助",
                                  }[e["language"]] ??
                                  '',
                            ),
                          ],
                        ),
                        gap,
                        label('// ${e["english"]}'),
                        title(e['name'], 19),
                        const SizedBox(height: 8),
                        Text(
                          '${stats?["points"] ?? "–"} 个知识点   /   ${stats?["questions"] ?? "–"} 道题',
                          style: const TextStyle(fontSize: 12, color: muted),
                        ),
                      ],
                    ),
                  ),
                  SizedBox(
                    width: MediaQuery.sizeOf(context).width < 360 ? 92 : 126,
                    height: 110,
                    child: Stack(
                      children: [
                        Center(
                          child: Image.asset(
                            'assets/${e["icon"] ?? 1}.png',
                            width: MediaQuery.sizeOf(context).width < 360
                                ? 92
                                : 126,
                          ),
                        ),
                        Positioned(
                          right: 0,
                          bottom: 0,
                          child: cut(
                            Container(
                              color: e['id'] == s.sid ? lime : chip,
                              padding: const EdgeInsets.all(4),
                              child: const Icon(Icons.north_east, size: 22),
                            ),
                          ),
                        ),
                      ],
                    ),
                  ),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }

  Widget desk() => Column(
    crossAxisAlignment: CrossAxisAlignment.stretch,
    children: [
      label('// STUDY WORKSPACE'),
      if (s.course == null)
        btn('添加课程', () => run(catalog))
      else ...[
        DropdownButton<int>(
          isExpanded: true,
          value: s.sid,
          items: [
            for (final e in s.subjects)
              DropdownMenuItem(
                value: e['id'] as int,
                child: title(e['name'], 18),
              ),
          ],
          onChanged: (v) => run(() => s.select(v!)),
        ),
        gap,
        Row(
          children: [
            Expanded(
              child: btn(
                '全科刷题',
                () => run(() => open('全科刷题')),
                icon: Icons.view_list_outlined,
              ),
            ),
            const SizedBox(width: 8),
            Expanded(
              child: btn(
                '快速 5 题',
                () => run(() => open('快速 5 题')),
                color: chip,
                icon: Icons.bolt,
              ),
            ),
          ],
        ),
        gap,
        Container(
          padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 6),
          color: paper,
          child: Row(
            children: [
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    label('// ${s.course!["english"]}'),
                    Text(
                      s.pack.isEmpty
                          ? '首次练习将下载题库'
                          : '${s.qs.length} 道题  /  已下载',
                      style: bold,
                    ),
                  ],
                ),
              ),
              Image.asset(
                'assets/${s.course!["icon"] ?? 1}.png',
                width: 92,
                height: 77,
              ),
            ],
          ),
        ),
        gap,
        cut(
          Material(
            color: ink,
            child: InkWell(
              onTap: () => run(() => open('我的收藏')),
              child: Padding(
                padding: const EdgeInsets.symmetric(
                  horizontal: 14,
                  vertical: 12,
                ),
                child: Row(
                  children: [
                    const Icon(Icons.star, color: lime, size: 21),
                    const SizedBox(width: 10),
                    const Text(
                      '我的收藏',
                      style: TextStyle(
                        color: Colors.white,
                        fontWeight: FontWeight.w700,
                        fontSize: 16,
                      ),
                    ),
                    const Spacer(),
                    if (s.starsPending)
                      const Icon(
                        Icons.cloud_upload_outlined,
                        color: Colors.white,
                        size: 17,
                      ),
                    const SizedBox(width: 8),
                    Text(
                      s.pack.isEmpty
                          ? 'FAVORITES'
                          : s.qs
                                .where(s.favorite)
                                .length
                                .toString()
                                .padLeft(2, '0'),
                      style: const TextStyle(
                        fontVariations: wide,
                        color: lime,
                        fontWeight: FontWeight.w800,
                        fontSize: 17,
                      ),
                    ),
                    const SizedBox(width: 12),
                    const Icon(Icons.north_east, color: Colors.white, size: 17),
                  ],
                ),
              ),
            ),
          ),
        ),
        const SizedBox(height: 8),
        for (final row in [
          [
            ('知识点', 'Read', Icons.menu_book_outlined),
            ('考前速览', 'Review', Icons.flash_on_outlined),
          ],
          [
            ('客观题', 'Objective', Icons.task_alt),
            ('主观题', 'Written', Icons.edit_note),
          ],
          [
            ('模拟考试', 'Mock exam', Icons.timer_outlined),
            ('错题集', 'Mistakes', Icons.history),
          ],
        ])
          Padding(
            padding: const EdgeInsets.only(bottom: 8),
            child: Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                for (final (i, item) in row.indexed) ...[
                  if (i == 1) const SizedBox(width: 8),
                  Expanded(
                    child: cut(
                      Material(
                        color: paper,
                        child: InkWell(
                          onTap: () => run(() => open(item.$1)),
                          child: Container(
                            padding: const EdgeInsets.all(12),
                            decoration: const BoxDecoration(
                              border: Border(
                                top: BorderSide(width: 2, color: ink),
                              ),
                            ),
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Row(
                                  children: [
                                    Expanded(child: label('// ${item.$2}')),
                                    Container(
                                      width: 12,
                                      height: 3,
                                      color: chip,
                                    ),
                                  ],
                                ),
                                const SizedBox(height: 7),
                                Row(
                                  children: [
                                    Expanded(child: title(item.$1, 17)),
                                    Icon(item.$3, size: 19),
                                  ],
                                ),
                              ],
                            ),
                          ),
                        ),
                      ),
                    ),
                  ),
                ],
              ],
            ),
          ),
        line('原始资料', () => run(() => open('原始资料')), icon: Icons.folder_open),
        line(
          s.pack.isEmpty ? '下载离线题包' : '更新离线题包',
          () => run(() => open('下载')),
          detail: s.pack.isEmpty
              ? '包含题目、答案和知识点'
              : '${s.pack["date"] ?? "已下载"}  /  ${s.qs.length} 题',
          icon: Icons.download,
        ),
        if (s.pack.isNotEmpty)
          line(
            '删除本机题包',
            () => run(() async {
              if (await confirm(context, '删除下载', '保留个人作答记录。')) {
                await Vault.put(s.key('pack${s.sid}'), null);
                s.pack = {};
              }
            }),
            icon: Icons.delete_outline,
            end: const Icon(Icons.chevron_right, size: 20),
          ),
      ],
    ],
  );
  Widget mine() => Column(
    crossAxisAlignment: CrossAxisAlignment.stretch,
    children: [
      section('PROFILE', s.user['nickname'] ?? s.user['username']),
      Text('@${s.user["username"]}   /   Android'),
      gap,
      line(
        '个人记录',
        () => run(() => showPage(const History())),
        icon: Icons.history,
      ),
      line(
        '课程与离线下载',
        () => setState(() => tab = 1),
        icon: Icons.cloud_download_outlined,
      ),
      line(
        '上传当前课程离线作答',
        () => run(() async {
          final n = s.log
              .where((e) => e['state'] == 'offline' && e['subject_id'] == s.sid)
              .length;
          if (n == 0) {
            msg('当前课程没有可安全上传的离线作答');
            return;
          }
          if (await confirm(
            context,
            '上传 $n 条作答',
            '将写入网页版记录。主观题可能消耗 AI 额度。题目或成绩有变化时保留本机记录。',
          )) {
            final count = await s.uploadPending();
            msg('已上传 $count 条，跳过 ${n - count} 条');
          }
        }),
        detail: s.course?['name'],
        icon: Icons.cloud_upload_outlined,
      ),
      line(
        '刷新账号与学习记录',
        () => run(s.refresh),
        detail: '本机保留 ${s.log.where((e) => e["local"] == true).length} 条未上传练习',
        icon: Icons.sync,
      ),
      SwitchListTile(
        contentPadding: EdgeInsets.zero,
        title: const Text('答对后自动下一题'),
        value: s.local['auto'] == true,
        onChanged: (v) {
          setState(() => s.local['auto'] = v);
          s.save();
        },
      ),
      gap,
      btn(
        '退出登录',
        () => run(() async {
          if (!await confirm(context, '退出登录', '本机离线记录将锁存，重新登录同一账号后可查看。')) {
            return;
          }
          try {
            await s.api.call('/logout', {});
          } catch (_) {
            msg('已退出本机，远端会话将在有效期后失效');
          }
          await s.clear();
          nav.currentState!.pushAndRemoveUntil(
            MaterialPageRoute(builder: (_) => const SignIn()),
            (_) => false,
          );
        }),
        color: chip,
      ),
    ],
  );
  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(
      title: brand(),
      actions: [
        IconButton(
          onPressed: () => run(s.refresh),
          icon: const Icon(Icons.sync),
          tooltip: '刷新',
        ),
      ],
    ),
    body: ground(
      Stack(
        children: [
          Positioned.fill(
            child: IgnorePointer(
              ignoring: busy,
              child: RefreshIndicator(
                onRefresh: () => run(s.refresh),
                child: ListView(
                  key: ValueKey(tab),
                  physics: const AlwaysScrollableScrollPhysics(),
                  padding: const EdgeInsets.all(18),
                  children: [
                    switch (tab) {
                      0 => home(),
                      1 => desk(),
                      2 => const Notes(),
                      _ => mine(),
                    },
                  ],
                ),
              ),
            ),
          ),
          if (busy) const LinearProgressIndicator(),
        ],
      ),
    ),
    bottomNavigationBar: SafeArea(
      child: Row(
        children: [
          for (final (i, name) in ['复习总览', '刷题', '记忆库', '我的'].indexed)
            Expanded(
              child: InkWell(
                onTap: () => setState(() => tab = i),
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    cut(
                      Container(
                        height: 6,
                        width: 44,
                        color: i == tab ? lime : Colors.transparent,
                      ),
                    ),
                    const SizedBox(height: 7),
                    label(['Home', 'Study', 'Memory', 'Me'][i], size: 9),
                    Text(
                      name,
                      style: bold.copyWith(color: i == tab ? ink : muted),
                    ),
                    const SizedBox(height: 8),
                  ],
                ),
              ),
            ),
        ],
      ),
    ),
  );
}
