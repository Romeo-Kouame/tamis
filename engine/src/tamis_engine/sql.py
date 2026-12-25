"""Fonctions SQL communes : nettoyage de surface, lecture des nombres et des dates.

Les colonnes s'appellent toujours c0, c1… : aucun nom venu du fichier n'entre dans le SQL.
"""

SPACE = r"[\s\x{00a0}\x{202f}\x{feff}]"
MISSING_MARKERS = (
    "", "-", "--", "---", "?", "n/a", "#n/a", "na", "nan", "null", "none", "nd", "n.d.",
    "vide", "(vide)", "non renseigné", "non renseigne", "#ref!", "#value!", "#div/0!",
)  # fmt: skip
CURRENCY = r"(?:f\s?cfa|cfa|xof|xaf|eur|euros?|usd|gbp|[€$£])"
THOUSANDS = r"[1-9]\d{0,2}"
CLOCK = r"\d{1,2}:\d{2}(:\d{2}(\.\d+)?)?(Z| ?[+-]\d{2}:?\d{2})?"
MONTHS = ["jan", "fev", "mar", "avr", "mai", "juin", "juil", "aou", "sep", "oct", "nov", "dec"]
MONTHS_EN = {"feb": 2, "apr": 4, "may": 5, "june": 6, "july": 7, "aug": 8}


def _month_case() -> str:
    pairs = [*((name, i) for i, name in enumerate(MONTHS, 1)), *MONTHS_EN.items()]
    return " ".join(f"WHEN starts_with(m, '{name}') THEN {i}" for name, i in pairs)


MACROS = f"""
CREATE MACRO squeeze(x) AS regexp_replace(
  regexp_replace(x, '^{SPACE}+|{SPACE}+$', '', 'g'), '{SPACE}{{2,}}', ' ', 'g');
CREATE MACRO is_marker(x) AS lower(squeeze(x)) IN ({", ".join(f"'{m}'" for m in MISSING_MARKERS)});
CREATE MACRO tidy(x) AS CASE WHEN x IS NULL OR is_marker(x) THEN NULL ELSE squeeze(x) END;

-- Nombres : l'unité est retirée, puis le style décimal est choisi pour toute la colonne.
CREATE MACRO unit(v) AS lower(regexp_replace(
  regexp_extract(v, '(?i)^({CURRENCY})\\s?[+−-]?\\d|\\d\\s?({CURRENCY}|%)$', 0), '[\\s\\d+−-]', '', 'g'));
CREATE MACRO bare(v) AS regexp_replace(replace(v, '−', '-'),
  '(?i)^{CURRENCY}{SPACE}?|{SPACE}?(?:{CURRENCY}|%)$', '', 'g');
CREATE MACRO is_comma(b) AS regexp_full_match(b,
  '[+-]?(\\d+|{THOUSANDS}([ .''’\\x{{00a0}}\\x{{202f}}]\\d{{3}})+)(,\\d+)?');
CREATE MACRO is_point(b) AS regexp_full_match(b,
  '[+-]?(\\d+|{THOUSANDS}([ ,''’\\x{{00a0}}\\x{{202f}}]\\d{{3}})+)(\\.\\d+)?([eE][+-]?\\d+)?');
CREATE MACRO number_comma(b) AS CASE WHEN is_comma(b) THEN try_cast(
  replace(regexp_replace(b, '[ .''’\\x{{00a0}}\\x{{202f}}]', '', 'g'), ',', '.') AS DOUBLE) END;
CREATE MACRO number_point(b) AS CASE WHEN is_point(b) THEN try_cast(
  regexp_replace(b, '[ ,''’\\x{{00a0}}\\x{{202f}}]', '', 'g') AS DOUBLE) END;

-- Dates : la forme écrite (style) est distinguée de la valeur.
CREATE MACRO date_style(v) AS CASE
  WHEN regexp_matches(v, '^\\d{{4}}-\\d{{1,2}}-\\d{{1,2}}([T ]{CLOCK})?$') THEN 'aaaa-mm-jj'
  WHEN regexp_matches(v, '^\\d{{4}}/\\d{{1,2}}/\\d{{1,2}}([T ]{CLOCK})?$') THEN 'aaaa/mm/jj'
  WHEN regexp_matches(v, '^\\d{{1,2}}/\\d{{1,2}}/\\d{{4}}( {CLOCK})?$') THEN 'jj/mm/aaaa'
  WHEN regexp_matches(v, '^\\d{{1,2}}-\\d{{1,2}}-\\d{{4}}( {CLOCK})?$') THEN 'jj-mm-aaaa'
  WHEN regexp_matches(v, '^\\d{{1,2}}\\.\\d{{1,2}}\\.\\d{{4}}( {CLOCK})?$') THEN 'jj.mm.aaaa'
  WHEN regexp_matches(v, '^\\d{{1,2}}/\\d{{1,2}}/\\d{{2}}$') THEN 'jj/mm/aa'
  WHEN regexp_matches(strip_accents(lower(v)), '^\\d{{1,2}}(er)? [a-z]{{3,9}}\\.? \\d{{4}}$') THEN 'jj mois aaaa'
END;
CREATE MACRO month_number(m) AS CASE {_month_case()} END;
CREATE MACRO first_part(v) AS try_cast(regexp_extract(v, '^\\d+') AS INTEGER);
CREATE MACRO second_part(v) AS try_cast(regexp_extract(v, '^\\d+\\D+(\\d+)', 1) AS INTEGER);
CREATE MACRO last_year(v) AS try_cast(regexp_extract(v, '^\\d+\\D+\\d+\\D(\\d+)', 1) AS INTEGER);
CREATE MACRO safe_date(y, m, d) AS try_cast(CASE WHEN y BETWEEN 1900 AND 2100
  THEN printf('%04d-%02d-%02d', y, m, d) END AS DATE);
CREATE MACRO read_date(v, month_first) AS CASE date_style(v)
  WHEN 'aaaa-mm-jj' THEN safe_date(first_part(v), second_part(v), last_year(v))
  WHEN 'aaaa/mm/jj' THEN safe_date(first_part(v), second_part(v), last_year(v))
  WHEN 'jj mois aaaa' THEN safe_date(try_cast(right(v, 4) AS INTEGER),
    month_number(regexp_extract(strip_accents(lower(v)), ' ([a-z]+)', 1)), first_part(v))
  WHEN 'jj/mm/aa' THEN safe_date(last_year(v) + CASE WHEN last_year(v) < 50 THEN 2000 ELSE 1900 END,
    CASE WHEN month_first THEN first_part(v) ELSE second_part(v) END,
    CASE WHEN month_first THEN second_part(v) ELSE first_part(v) END)
  ELSE safe_date(last_year(v),
    CASE WHEN month_first THEN first_part(v) ELSE second_part(v) END,
    CASE WHEN month_first THEN second_part(v) ELSE first_part(v) END)
END;
CREATE MACRO read_clock(v) AS try_cast(regexp_extract(v, '\\d{{1,2}}:\\d{{2}}(:\\d{{2}}(\\.\\d+)?)?') AS TIME);
CREATE MACRO is_flag(v) AS lower(v) IN
  ('oui', 'non', 'vrai', 'faux', 'true', 'false', 'yes', 'no', 'o', 'n', 'y');
CREATE MACRO read_flag(v) AS CASE WHEN is_flag(v)
  THEN lower(v) IN ('oui', 'vrai', 'true', 'yes', 'o', 'y') END;
"""  # noqa: S608
