import 'dart:async';
import 'dart:convert';
import 'dart:io';
import 'package:flutter/services.dart';

typedef J = Map<String, dynamic>;
List<J> rows(dynamic v) => (v as List? ?? []).cast<J>();
List<String> strings(dynamic v) => v is List ? v.map((s) => '$s').toList() : [];
String txt(dynamic v) => v == null
    ? ''
    : v is List
    ? v.join('\n')
    : v.toString();
const kinds = {
  'choice': '单选题',
  'boolean': '判断题',
  'multiple': '多选题',
  'blank': '填空题',
  'matching': '匹配题',
  'short': '简答题',
  'definition': '名词解释',
  'essay': '论述题',
  'other': '其他',
};
bool subjective(J q) =>
    const {'short', 'definition', 'essay'}.contains(q['kind']);
String ref(J q) => txt(q['original_excerpt']).trim().isNotEmpty
    ? txt(q['original_excerpt'])
    : txt(q['standard_answer']);
String norm(String s) => s.trim().replaceAll(RegExp(r'\s+'), ' ').toLowerCase();
num? score(J q, String v) {
  final a = txt(q['standard_answer']);
  if (a.isEmpty || subjective(q)) return null;
  if (q['terms'] != null) {
    if (v.length != a.length) return null;
    return 10 *
        List.generate(
          a.length,
          (i) => a[i] == v[i] ? 1 : 0,
        ).reduce((x, y) => x + y) /
        a.length;
  }
  if (q['kind'] == 'multiple') {
    final x = v.split('\n').toSet(), y = a.split('\n').toSet();
    return x.length == y.length && x.containsAll(y) ? 10 : 0;
  }
  return norm(a) == norm(v) ? 10 : 0;
}

List<J> mergeQuestions(List<J> full, List<J> training) {
  final byId = {for (final q in full) q['id']: q};
  return training.map((q) {
    final item = <String, dynamic>{...?byId[q['id']], ...q};
    if (q['terms'] != null) {
      final opts = strings(q['options']);
      final ids = q['match_ids'] as List;
      final indices = ids
          .map((id) => opts.indexOf(txt(byId[id]?['standard_answer'])))
          .toList();
      if (indices.contains(-1) || indices.toSet().length != opts.length) {
        throw '匹配组版本变化，请重新下载';
      }
      item['standard_answer'] = indices.map((i) => 'ABCDE'[i]).join();
      item['explanation'] = ids
          .map((id) => txt(byId[id]?['explanation']))
          .where((e) => e.isNotEmpty)
          .join('\n');
    }
    if (byId[q['id']] == null) throw '题库版本变更，请重试';
    return item;
  }).toList();
}

class Fault implements Exception {
  final int status;
  final String message;
  Fault(this.status, this.message);
  @override
  String toString() => message;
}

class Vault {
  static const channel = MethodChannel('recall/device');
  static Future<dynamic> read(String name) async {
    final raw = await channel.invokeMethod<String>('read', {'name': name});
    return raw == null ? null : jsonDecode(raw);
  }

  static Future<void> put(String name, Object? value) =>
      channel.invokeMethod<void>(value == null ? 'erase' : 'save', {
        'name': name,
        'value': jsonEncode(value),
      });
}

class Api {
  static const base = String.fromEnvironment(
    'RECALL_URL',
    defaultValue: 'http://127.0.0.1:8080',
  );
  final client = HttpClient()
    ..connectionTimeout = const Duration(seconds: 7)
    ..userAgent = 'RECALL Android';
  String cookie = '';
  int offset = 0;
  Future<dynamic> call(String path, [Object? body, String? verb]) async {
    final method = verb ?? (body == null ? 'GET' : 'POST');
    final uri = Uri.parse('$base/api$path');
    final raw = body == null ? '' : jsonEncode(body);
    final payload = path == '/login'
        ? (body as J)['username']
        : path == '/register'
        ? (body as J)['code']
        : raw;
    final proof = await Vault.channel.invokeMethod<String>('sign', {
      'time': DateTime.now().millisecondsSinceEpoch ~/ 1000 + offset,
      'body': payload,
      'path': uri.path + (uri.hasQuery ? '?${uri.query}' : ''),
      'method': method,
    });
    final req = await client
        .openUrl(method, uri)
        .timeout(const Duration(seconds: 10));
    req.followRedirects = false;
    req.headers.set('X-Recall', '1');
    req.headers.set('X-Recall-Proof', proof!);
    if (cookie.isNotEmpty) req.headers.set('Cookie', cookie);
    if (body != null) {
      req.headers.contentType = ContentType.json;
      req.add(utf8.encode(raw));
    }
    final res = await req.close().timeout(
      Duration(seconds: method == 'GET' ? 25 : 100),
    );
    final t = int.tryParse(res.headers.value('x-recall-time') ?? '');
    if (t != null) offset = t - DateTime.now().millisecondsSinceEpoch ~/ 1000;
    final text = await utf8.decoder
        .bind(res)
        .join()
        .timeout(const Duration(seconds: 30));
    dynamic result;
    try {
      result = jsonDecode(text);
    } catch (_) {
      throw Fault(res.statusCode, '服务暂不可用 · ${res.statusCode}');
    }
    if (res.statusCode >= 300 || res.statusCode == 202) {
      throw Fault(
        res.statusCode,
        result is Map ? txt(result['detail'] ?? '请求未完成') : '请求失败',
      );
    }
    if (path == '/login' || path == '/register') {
      final c = res.cookies.firstWhere((e) => e.value.isNotEmpty);
      cookie = '${c.name}=${c.value}';
    }
    return result;
  }
}

String signatureOf(J item) => jsonEncode([
  item['question'],
  item['options'],
  item['terms'],
  item['standard_answer'],
]);

class Study {
  final Api api;
  Study({Api? client}) : api = client ?? Api();
  J user = {}, records = {}, local = {}, pack = {};
  List<J> subjects = [], notes = [];
  int sid = 0;
  bool online = false;
  int expires = 0;
  String key(String suffix) => 'u${user["id"]}_$suffix';
  J? get course => subjects.where((e) => e['id'] == sid).firstOrNull;
  List<J> get qs => rows(pack['qs']);
  List<J> get points => rows(pack['points']);
  List<J> get log => rows(local['log']);
  J get results => {...?records['results'] as J?, ...?local['results'] as J?};
  Future<void> save() => Vault.put(key('local'), local);
  Future<void> persist() async {
    await Vault.put(key('profile'), {
      'subjects': subjects,
      'records': records,
      'notes': notes,
      'sid': sid,
    });
    await Vault.put('session', {
      'user': user,
      'cookie': api.cookie,
      'expires': expires,
    });
  }

  Future<void> init() async {
    final s = await Vault.read('session');
    if (s == null) return;
    user = s['user'];
    api.cookie = s['cookie'];
    expires = s['expires'];
    if (DateTime.now().millisecondsSinceEpoch > expires) {
      await clear();
      return;
    }
    final p = await Vault.read(key('profile')) ?? {};
    subjects = rows(p['subjects']);
    records = p['records'] ?? {};
    notes = rows(p['notes']);
    sid = p['sid'] ?? 0;
    local = await Vault.read(key('local')) ?? {};
    if (course != null) pack = await Vault.read(key('pack$sid')) ?? {};
    try {
      await refresh();
    } on Fault catch (e) {
      if (e.status == 401 || e.status == 403) {
        await clear();
        rethrow;
      }
    } on IOException catch (_) {
      online = false;
    } on TimeoutException catch (_) {
      online = false;
    }
  }

  Future<void> clear() async {
    api.cookie = '';
    user = {};
    local = {};
    subjects = [];
    pack = {};
    records = {};
    notes = [];
    sid = 0;
    online = false;
    await Vault.put('session', null);
  }

  Future<void> login(String name, String pass, bool join) async {
    await api.call('/health');
    user = await api.call(join ? '/register' : '/login', {
      if (join) 'code': name else 'username': name,
      'password': pass,
    });
    expires = DateTime.now()
        .add(const Duration(days: 7))
        .millisecondsSinceEpoch;
    local = await Vault.read(key('local')) ?? {};
    await refresh();
  }

  int questionId(J q) =>
      (q['match_ids'] as List?)?.firstOrNull ?? q['question_id'] ?? q['id'];
  Set<int> get mistakeIds => {
    ...?(records['mistake_ids'] as List?)?.cast<int>(),
    ...?(local['missed'] as List?)?.cast<int>(),
    for (final e in [...rows(records['mistakes']), ...log])
      if (e['question_id'] is int &&
          txt(e['value']).trim().isNotEmpty &&
          (e['score'] ?? 10) < 10)
        e['question_id'] as int,
  };
  Future<void> reloadHistory() async {
    try {
      records = await api.call('/records');
      await persist();
    } on IOException {
      online = false;
    } on TimeoutException {
      online = false;
    }
  }

  bool favorite(J q) => local['stars']?['${questionId(q)}'] == true;
  bool get starsPending => (local['starQueue'] as J?)?.isNotEmpty ?? false;

  Future<void> setStar(int id, bool saved) async {
    final key = '$id';
    final stars = local.putIfAbsent('stars', () => <String, dynamic>{}) as J;
    final queue =
        local.putIfAbsent('starQueue', () => <String, dynamic>{}) as J;
    final previous = stars[key];
    final pending = queue[key];
    if (saved) {
      stars[key] = true;
    } else {
      stars.remove(key);
    }
    queue[key] = saved;
    try {
      await save();
    } catch (_) {
      if (previous == null) {
        stars.remove(key);
      } else {
        stars[key] = previous;
      }
      if (pending == null) {
        queue.remove(key);
      } else {
        queue[key] = pending;
      }
      rethrow;
    }
    if (online) await syncStars(reload: false);
  }

  Future<void> _starWrites = Future.value();
  Future<void> syncStars({bool reload = true}) {
    final owner = local;
    final task = _starWrites.then((_) async {
      if (!identical(owner, local)) return;
      final queue = owner['starQueue'] as J? ?? <String, dynamic>{};
      try {
        for (final e in queue.entries.toList()) {
          if (!identical(owner, local)) return;
          if (queue[e.key] != e.value) continue;
          try {
            await api.call('/favorites/${e.key}', {'saved': e.value});
          } on Fault catch (err) {
            if (err.status != 403 && err.status != 404) rethrow;
            if (queue[e.key] == e.value) (owner['stars'] as J?)?.remove(e.key);
          }
          if (!identical(owner, local)) return;
          if (queue[e.key] == e.value) queue.remove(e.key);
          await save();
        }
        if (reload) {
          final ids = await api.call('/favorites') as List;
          if (!identical(owner, local)) return;
          final state = <String, dynamic>{for (final id in ids) '$id': true};
          for (final e in (owner['starQueue'] as J? ?? {}).entries) {
            if (e.value == true) {
              state[e.key] = true;
            } else {
              state.remove(e.key);
            }
          }
          owner['stars'] = state;
          await save();
        }
      } on IOException {
        return;
      } on TimeoutException {
        return;
      }
    });
    _starWrites = task.catchError((Object _) {});
    return task;
  }

  Future<void> refresh() async {
    final me = await api.call('/me');
    if (me['id'] != user['id']) throw Fault(401, '账号已变化');
    user = me;
    final updated = rows(await api.call('/subjects'));
    for (final c in subjects) {
      if (!updated.any((e) => e['id'] == c['id'])) {
        await Vault.put(key('pack${c["id"]}'), null);
      }
    }
    subjects = updated;
    if (course == null) {
      sid = subjects.any((e) => e['id'] == user['recent'])
          ? user['recent']
          : subjects.firstOrNull?['id'] ?? 0;
    }
    pack = await Vault.read(key('pack$sid')) ?? {};
    records = await api.call('/records');
    await syncStars();
    final pendingIds = log
        .where((e) => e['local'] == true)
        .map((e) => e['question_id'].toString())
        .toSet();
    (local['results'] as J?)?.removeWhere((id, _) => !pendingIds.contains(id));
    await save();
    notes = rows(await api.call('/memories'));
    online = true;
    await persist();
  }

  Future<void> select(int id) async {
    sid = id;
    pack = await Vault.read(key('pack$id')) ?? {};
    await persist();
    if (online) {
      try {
        await api.call('/subjects/$id/visit', {});
      } on IOException {
        online = false;
      }
    }
  }

  Future<void> download() async {
    final id = sid;
    final full = rows(await api.call('/subjects/$id/questions'));
    final tr = rows(await api.call('/subjects/$id/questions?view=training'));
    final pts = rows(await api.call('/subjects/$id/points'));
    final data = {
      'qs': mergeQuestions(full, tr),
      'points': pts,
      'revision': DateTime.now().microsecondsSinceEpoch,
      'date': DateTime.now().toIso8601String().substring(0, 10),
    };
    await Vault.put(key('pack$id'), data);
    if (sid == id) pack = data;
    online = true;
  }

  Future<int> uploadPending() async {
    // Only transmit attempts which never left this device. Never replay ambiguous writes.
    final pending = log
        .where((e) => e['state'] == 'offline' && e['subject_id'] == sid)
        .toList()
        .reversed;
    if (pending.isEmpty) return 0;
    final fresh = mergeQuestions(
      rows(await api.call('/subjects/$sid/questions')),
      rows(await api.call('/subjects/$sid/questions?view=training')),
    );
    final byId = {for (final q in fresh) q['id']: q};
    final remote = await api.call('/records');
    final original = remote['results'];
    var sent = 0;
    for (final e in pending) {
      final id = e['question_id'];
      final item = byId[id];
      if (item == null ||
          signatureOf(item) != e['content'] ||
          original['$id'] != e['previous']) {
        e['state'] = 'changed';
        await save();
        continue;
      }
      e['state'] = 'unconfirmed';
      await save();
      final f = await api.call('/practice/$id', {'value': e['value']});
      e['local'] = false;
      e['state'] = 'confirmed';
      e['score'] = f['grade']?['score'];
      for (final slot in ['round$sid', 'quick$sid']) {
        final saved = local[slot]?['answers']?['$id'];
        if (saved != null && saved['at'] == e['at']) {
          saved['feedback'] = f;
          saved['score'] = e['score'];
          saved['local'] = false;
        }
      }
      sent++;
      await save();
    }
    await refresh();
    return sent;
  }

  Future<void> ready() async {
    if (pack.isEmpty) await download();
  }
}
