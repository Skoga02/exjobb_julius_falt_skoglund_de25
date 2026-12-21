{# Use the schema from +schema exactly as written (SRC, CORE, MARTS), without the target schema prefix.
The optional var schema_suffix (used by experiments/exp3_error_detection.py) is appended, so an
experiment can write to separate schemas such as CORE_EXP3. #}
{% macro generate_schema_name(custom_schema_name, node) -%}
    {%- set suffix = var('schema_suffix', '') -%}
    {%- if custom_schema_name is none -%}
        {{ target.schema ~ suffix }}
    {%- else -%}
        {{ (custom_schema_name | trim) ~ suffix }}
    {%- endif -%}
{%- endmacro %}
