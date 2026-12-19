"""Nur für instrumentierte Quelltests ohne Prelude, nicht für Erweiterungstests."""


def with_player_bridge(source):
    # Nur die Abhängigkeit der Auflösung einsetzen. Download- und Adaptertests
    # verwenden im selben Dokument absichtlich andere bzw. fehlende Brücken.
    start = source.index('  async function finalUrl(')
    body = source[start:]
    return source[:start] + body.replace('const xhr = gmXhr();', '''
    const xhr = o => {
      if (o.kadriPurpose !== 'player-resolve') throw Error('unexpected purpose');
      const ctl = new AbortController();
      fetch(o.url, {headers: o.headers, signal: ctl.signal}).then(
        r => o.onload({readyState: 4, status: r.status, finalUrl: r.url}),
        () => o.onerror({status: 0}));
      return {abort: () => ctl.abort()};
    };''', 1)
