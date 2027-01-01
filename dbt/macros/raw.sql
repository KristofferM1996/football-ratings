{% macro load_raw() %}
  {# The pinned files contain exactly one physical line per CSV record. #}
  {% set files = {
      'results': 'date home_team away_team home_score away_score tournament city country neutral',
      'goalscorers': 'date home_team away_team team scorer minute own_goal penalty assist',
      'shootouts': 'date home_team away_team winner first_shooter',
      'former_names': 'current former start_date end_date'
  } %}
  {% for name, columns in files.items() %}
    {% set fields = columns.split() %}
    {# Drop a byte order mark and Windows line endings before splitting. #}
    {% set content %}replace(replace(decode(content,'UTF-8'), '\uFEFF', ''), chr(13), ''){% endset %}
    {% set source %}read_files('/Volumes/{{ target.database }}/{{ target.schema }}/snapshot/{{ name }}.csv',
                        format => 'binaryFile'){% endset %}
    {% set header = run_query("select split(" ~ content ~ ", chr(10))[0] as header from " ~ source) %}
    {% if execute and header.columns[0].values() | list != [fields | join(',')] %}
      {{ exceptions.raise_compiler_error("Unexpected header: " ~ name) }}
    {% endif %}
    {% set stmt %}
      create or replace table {{ target.database }}.{{ target.schema }}.raw_{{ name }}
      using delta as
      with numbered as (
        select pos + 1 as line, record
        from {{ source }}
        lateral view posexplode(split({{ content }}, chr(10))) as pos, record
        where pos > 0 and length(trim(record)) > 0
      ), parsed as (
        select line, from_csv(record,
          '{{ fields | join(" STRING, ") }} STRING',
          map('mode','FAILFAST','escape',chr(34))) as row_data
        from numbered
      )
      select line,
        {% for field in fields %}
        nullif(nullif(trim(row_data.`{{ field }}`), ''), 'NA') as `{{ field }}`{% if not loop.last %},{% endif %}
        {% endfor %}
      from parsed
    {% endset %}
    {% do run_query(stmt) %}
  {% endfor %}
{% endmacro %}
