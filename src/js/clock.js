// Pure Public Domain Day clock logic. No DOM, no string date parsing.
//
// `zone` is 'utc' (January 1, 00:00 UTC, the default) or 'local' (the
// visitor's own midnight, via ?tz=local). All zone-aware reads use the
// matching get* / getUTC* Date methods so the two zones stay in sync.

export function pdDay(year, zone) {
  if (zone === 'utc') {
    return new Date(Date.UTC(year, 0, 1));
  }
  return new Date(year, 0, 1);
}

export function ymd(now, zone) {
  if (zone === 'utc') {
    return {
      y: now.getUTCFullYear(),
      m: now.getUTCMonth() + 1,
      d: now.getUTCDate(),
    };
  }
  return { y: now.getFullYear(), m: now.getMonth() + 1, d: now.getDate() };
}

export function isPdDay(now, zone) {
  const { m, d } = ymd(now, zone);
  return m === 1 && d === 1;
}

export function chooseView(now, years, zone) {
  const cur = ymd(now, zone).y;
  let recent = null;
  for (const year of years) {
    if (year <= cur && (recent === null || year > recent)) {
      recent = year;
    }
  }
  if (isPdDay(now, zone) && years.includes(cur)) {
    return { mode: 'today', year: cur, target: null, recent };
  }
  if (years.includes(cur + 1)) {
    return {
      mode: 'countdown',
      year: cur + 1,
      target: pdDay(cur + 1, zone),
      recent,
    };
  }
  return { mode: 'countdown', year: null, target: pdDay(cur + 1, zone), recent };
}

export function previousYears(now, years, zone) {
  const cur = ymd(now, zone).y;
  const out = [];
  for (const year of years) {
    if (year > cur) {
      continue;
    }
    if (isPdDay(now, zone) && years.includes(cur) && year === cur) {
      continue;
    }
    out.push(year);
  }
  return out.sort((a, b) => b - a);
}

export function timeLeft(now, target) {
  const delta = Math.floor(Math.max(0, target - now) / 1000);
  return {
    days: Math.floor(delta / 86400),
    hours: Math.floor(delta / 3600) % 24,
    minutes: Math.floor(delta / 60) % 60,
    seconds: delta % 60,
  };
}

function twoDigits(n) {
  return String(n).padStart(2, '0');
}

export function formatCountdown(t) {
  const days = t.days === 1 ? '1 day' : `${t.days} days`;
  return `${days} ${twoDigits(t.hours)}:${twoDigits(t.minutes)}:${twoDigits(t.seconds)}`;
}

export function formatCountdownSpoken(t) {
  const parts = [];
  if (t.days) {
    parts.push(`${t.days} day${t.days === 1 ? '' : 's'}`);
  }
  if (t.hours) {
    parts.push(`${t.hours} hour${t.hours === 1 ? '' : 's'}`);
  }
  if (t.minutes) {
    parts.push(`${t.minutes} minute${t.minutes === 1 ? '' : 's'}`);
  }
  if (parts.length === 0) {
    return '0 minutes';
  }
  return parts.join(', ');
}

export function parseZone(search) {
  return new URLSearchParams(search).get('tz') === 'local' ? 'local' : 'utc';
}

export function publishedYearFor(year) {
  return year - 96;
}
