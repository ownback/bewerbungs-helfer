#!/usr/bin/env python3
"""Arbeitsweg mit Bus und Bahn prüfen (Regel jobs.commute in references/job-search.md).

Liest goal.commute aus einem oder zwei Profilen, misst mit der öffentlichen Fahrplanauskunft EFA-BW
von jedem möglichen Wohnort (home_candidates) zu jedem offenen Arbeitsort aus dem Ledger und zu jedem
Zusatzort (extra_destinations) und zeigt, welche Wohnorte die Grenzen einhalten. Mit zwei Profilen
(shared_home_with) zählt nur ein Wohnort, der für beide passt.

Messung: Dienstag nach dem Fahrplanwechsel im Dezember vor dem Ausbildungsjahr (Fahrplan des Beginns), Ankunft
06:45–08:00, schnellste Verbindung in diesem Fenster. Ergebnisse werden in .tmp/commute/cache.json
zwischengespeichert; --refresh misst neu.

  python3 tools/commute.py profile/<name> [<pfad>/profile/<name2>] [--extra .tmp/commute/neu.json]

--extra: JSON-Liste noch nicht erfasster Stellen [{"profile": "<name>", "company": "...", "address": "..."}].
"""
import argparse, json, pathlib, sys, time, urllib.parse, urllib.request
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

ROOT = pathlib.Path(__file__).resolve().parent.parent
CACHE = ROOT / '.tmp/commute/cache.json'
EFA = 'https://www.efa-bw.de/nvbw'
UA = {'User-Agent': 'bewerbungs-helfer/1.0 (route planning)'}
TZ = ZoneInfo('Europe/Berlin')
CLOSED = {'withdrawn', 'dropped', 'rejected'}
print = __import__('functools').partial(print, flush=True)


def http_json(url):
    for i in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
                return json.loads(r.read())
        except Exception as e:  # Netzfehler: kurz warten, erneut
            err = e
            time.sleep(3 * (i + 1))
    raise err


def efa(path, **params):
    return http_json(f'{EFA}/{path}?' + urllib.parse.urlencode({'outputFormat': 'rapidJSON', **params}))


def geocode(q, cache):
    if q in cache['geo']:
        return cache['geo'][q]
    u = 'https://nominatim.openstreetmap.org/search?' + urllib.parse.urlencode(
        {'q': q, 'format': 'json', 'limit': 1, 'countrycodes': 'de'})
    r = http_json(u)
    time.sleep(1.1)  # Nutzungsregel von Nominatim: höchstens eine Anfrage pro Sekunde
    if not r and ',' in q:
        res = geocode(q.split(',', 1)[1].strip(), cache)
    else:
        res = [float(r[0]['lat']), float(r[0]['lon'])] if r else None
    cache['geo'][q] = res
    return res


def stop_id(name, cache):
    if name not in cache['stops']:
        locs = efa('XML_STOPFINDER_REQUEST', type_sf='any', name_sf=name)['locations']
        locs = [l for l in locs if l.get('type') == 'stop'] or locs  # Haltestellen vor Straßen und Orten
        best = max(locs, key=lambda l: (l.get('isBest', False), l.get('matchQuality', 0)))
        cache['stops'][name] = best['id']
        cache.setdefault('stop_names', {})[name] = best.get('name', '')
    return cache['stops'][name]


def measure_day(start: str) -> str:
    """Dienstag nach dem Fahrplanwechsel (zweiter Sonntag im Dezember) vor dem Ausbildungsjahr: erster normaler
    Werktag im Fahrplan des Beginns. Die Auskunft hat meist nur wenige Wochen im Voraus alle Linien; liegt der Tag
    schon in der Vergangenheit, zählt der Dienstag in zwei Wochen."""
    year = int(start[:4]) if start[:4].isdigit() else date.today().year
    d = date(year - 1, 12, 1)
    second_sunday = d + timedelta(days=(6 - d.weekday()) % 7 + 7)
    day = second_sunday + timedelta(days=2)
    if day < date.today():
        day = date.today() + timedelta(days=14)
        day += timedelta(days=(1 - day.weekday()) % 7)
    return day.strftime('%Y%m%d')


def trip(origin, dest, dest_type, day, cache, refresh):
    key = f'{day}|{origin}|{dest}'
    if key in cache['trips'] and not refresh:
        return cache['trips'][key]
    d = efa('XML_TRIP_REQUEST2', type_origin='any', name_origin=origin, type_destination=dest_type,
            name_destination=dest, itdDate=day, itdTime='0800', itdTripDateTimeDepArr='arr',
            calcNumberOfTrips=5, useRealtime=0)
    best = None
    for j in d.get('journeys', []):
        legs = j.get('legs', [])
        dep, arr = legs[0]['origin'].get('departureTimePlanned'), legs[-1]['destination'].get('arrivalTimePlanned')
        if not dep or not arr:
            continue
        s = datetime.fromisoformat(dep.replace('Z', '+00:00')).astimezone(TZ)
        a = datetime.fromisoformat(arr.replace('Z', '+00:00')).astimezone(TZ)
        if not (6 * 60 + 45 <= a.hour * 60 + a.minute <= 8 * 60):
            continue
        mins = int((a - s).total_seconds() // 60)
        lines = ' → '.join((leg.get('transportation') or {}).get('disassembledName')
                           or (leg.get('transportation') or {}).get('name') or 'Fuß' for leg in legs)
        if best is None or mins < best[0]:
            best = [mins, f'{s:%H:%M}–{a:%H:%M}', lines]
    if best is None and d.get('journeys') and all(
            not (leg.get('transportation') or {}).get('name') for leg in d['journeys'][0].get('legs', [])):
        best = [0, '', 'zu Fuß']  # Ziel liegt am Wohnort
    cache['trips'][key] = best
    time.sleep(0.3)
    return best


def load_profile(path: pathlib.Path):
    name = path.name
    prof = json.loads((path / f'assets/profile/{name}_profile.json').read_text(encoding='utf-8'))
    goal = prof.get('goal', {})
    jobs = []
    ledger = path / 'applications/ledger.json'
    if ledger.exists():
        for e in json.loads(ledger.read_text(encoding='utf-8'))['entries']:
            if e.get('status') in CLOSED:
                continue
            job = path / e['folder'] / 'job_information/job.json'
            locs = json.loads(job.read_text(encoding='utf-8')).get('locations') or [] if job.exists() else []
            addrs = [', '.join(x for x in (l.get('street', ''), f"{l.get('postal_code', '')} {l.get('city', '')}".strip()) if x)
                     for l in locs] or [e.get('search_city', '')]
            for a in addrs:
                jobs.append({'company': e['company'], 'status': e['status'], 'address': a or e['company']})
    return name, goal, jobs


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('profiles', nargs='+', help='Profilordner profile/<name> (auch aus einem anderen Worktree)')
    ap.add_argument('--extra', help='JSON-Liste noch nicht erfasster Stellen')
    ap.add_argument('--refresh', action='store_true', help='Zwischenspeicher ignorieren und neu messen')
    ap.add_argument('--out', help='Ergebnis als JSON (Standard: .tmp/commute/<namen>.json)')
    a = ap.parse_args()

    CACHE.parent.mkdir(parents=True, exist_ok=True)
    cache = json.loads(CACHE.read_text()) if CACHE.exists() else {}
    for k in ('geo', 'stops', 'trips'):
        cache.setdefault(k, {})
    people = {}
    for p in a.profiles:
        name, goal, jobs = load_profile(pathlib.Path(p).resolve())
        c = goal.get('commute')
        if not c:
            sys.exit(f'{name}: goal.commute fehlt im Profil (references/profile-schema.md)')
        people[name] = {'commute': c, 'jobs': jobs, 'day': measure_day(goal.get('start', ''))}
    if a.extra:
        for x in json.loads(pathlib.Path(a.extra).read_text(encoding='utf-8')):
            if x['profile'] in people:
                people[x['profile']]['jobs'].append({'company': x['company'], 'status': 'neu', 'address': x['address']})

    homes = sorted({h for p in people.values() for h in p['commute']['home_candidates']},
                   key=lambda h: [h in p['commute']['home_candidates'] for p in people.values()].count(False))
    result = {'homes': homes, 'people': {}}
    # Erst alles geokodieren (Nominatim: nacheinander), dann alle Fahrten parallel messen
    tasks = set()
    for p in people.values():
        for j in p['jobs']:
            j['geo'] = geocode(j['address'], cache)
            if j['geo']:
                for h in homes:
                    tasks.add((stop_id(h, cache), f"{j['geo'][1]:.6f}:{j['geo'][0]:.6f}:WGS84[dd.ddddd]", 'coord', p['day']))
        for x in p['commute'].get('extra_destinations', []):
            for h in homes:
                if h != x['place']:
                    tasks.add((stop_id(h, cache), stop_id(x['place'], cache), 'any', p['day']))
    CACHE.write_text(json.dumps(cache, ensure_ascii=False, indent=1))
    todo = [t for t in tasks if a.refresh or f'{t[3]}|{t[0]}|{t[1]}' not in cache['trips']]
    print(f'{len(tasks)} Fahrten, davon {len(todo)} neu zu messen')
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=6) as ex:
        for i, _ in enumerate(ex.map(lambda t: trip(*t, cache, True), todo), 1):
            if i % 50 == 0:
                print(f'  {i}/{len(todo)}')
                try:
                    CACHE.write_text(json.dumps(cache, ensure_ascii=False, indent=1))
                except RuntimeError:  # Zwischenspeicher wird gerade von einem anderen Thread erweitert
                    pass
    try:
        for name, p in people.items():
            lim = p['commute']['max_minutes']
            rows = []
            for j in p['jobs']:
                g = j['geo']
                times = {}
                for h in homes:
                    t = trip(stop_id(h, cache), f'{g[1]:.6f}:{g[0]:.6f}:WGS84[dd.ddddd]', 'coord', p['day'], cache, a.refresh) if g else None
                    times[h] = t
                rows.append({**j, 'times': times})
                CACHE.write_text(json.dumps(cache, ensure_ascii=False, indent=1))
            extras = []
            for x in p['commute'].get('extra_destinations', []):
                extras.append({**x, 'times': {h: ([0, '', 'am Ort'] if h == x['place'] else
                                                  trip(stop_id(h, cache), stop_id(x['place'], cache), 'any', p['day'], cache, a.refresh))
                                              for h in homes}})
            result['people'][name] = {'limit': lim, 'jobs': rows, 'extras': extras}
    finally:
        CACHE.write_text(json.dumps(cache, ensure_ascii=False, indent=1))

    def ok(t, lim):
        return t is not None and t[0] <= lim

    summary = []
    for h in homes:
        line = {'home': h, 'fits': True}
        for name, r in result['people'].items():
            extras_ok = all(ok(x['times'][h], x['max_minutes']) for x in r['extras'])
            jobs_ok = [j['company'] for j in r['jobs'] if ok(j['times'][h], r['limit'])]
            line[name] = {'extras_ok': extras_ok, 'jobs': jobs_ok}
            line['fits'] &= extras_ok and bool(jobs_ok)
        summary.append(line)
    result['summary'] = summary
    out = pathlib.Path(a.out) if a.out else CACHE.parent / ('_'.join(people) + '.json')
    out.write_text(json.dumps(result, ensure_ascii=False, indent=1))

    for name, r in result['people'].items():
        print(f'\n## {name} (Grenze {r["limit"]} min)')
        print('| Firma | Stand | ' + ' | '.join(h.replace(' Bahnhof', '').replace(' Hauptbahnhof', ' Hbf') for h in homes) + ' |')
        print('|---|---|' + '---|' * len(homes))
        for j in sorted(r['jobs'], key=lambda j: min([t[0] for t in j['times'].values() if t] or [999])):
            cells = ['–' if t is None else f"{'✓' if t[0] <= r['limit'] else '✗'} {t[0]}" for t in j['times'].values()]
            print(f"| {j['company'][:40]} | {j['status']} | " + ' | '.join(cells) + ' |')
        for x in r['extras']:
            cells = ['–' if t is None else f"{'✓' if t[0] <= x['max_minutes'] else '✗'} {t[0]}" for t in x['times'].values()]
            print(f"| → {x['place']} ({x.get('why', '')}) | Zusatzort | " + ' | '.join(cells) + ' |')
    print('\n## Wohnorte')
    for s in summary:
        parts = [f"{n}: {len(s[n]['jobs'])} Stellen{'' if s[n]['extras_ok'] else ', Zusatzort zu weit'}" for n in people]
        print(f"- {'✓' if s['fits'] else '✗'} {s['home']}: " + '; '.join(parts))
    print(f'\nErgebnis: {out.relative_to(ROOT) if out.is_relative_to(ROOT) else out}')


if __name__ == '__main__':
    main()
