import type { JsonSchema } from '@core/api/documents.service';
import type { FieldDef, FormDef } from '@stupa-makers/ui-kit';

/**
 * The form of a document type from its `schema.json` (spec 003313), and the way between the
 * `data` of the type and the value of the kit form.
 *
 * Each property that holds a value becomes one field of the kit form: a string a text,
 * a long text, a date, an address or a choice; a number a number; a yes/no a checkbox. An
 * object nests its fields under its dot path (`recipient.name`); an object or a list at the
 * top is a section of its own. A list becomes a repeat with the fields of one entry; a list
 * of plain values has the single field `_`. A file in base64 has no field: the platform
 * fills it, never a person. The label of a field is the `title` of the schema, else its key.
 */

type Schema = Readonly<Record<string, unknown>>;
type Data = Readonly<Record<string, unknown>>;

/** The key of the field of one entry of a list of plain values. */
export const ITEM = '_';
/** The key of the section of the plain values at the top. */
const MAIN = 'main';
/** A date that the schema writes as a pattern instead of `format: date`. */
const DATE_PATTERN = /^\^\[0-9\]\{4\}-.*\$$/;

const isRecord = (v: unknown): v is Schema => !!v && typeof v === 'object' && !Array.isArray(v);

/** The schema behind a local `$ref` (`#/$defs/name`); any other reference stays as it is. */
function resolved(schema: Schema, root: Schema): Schema {
  const ref = schema['$ref'];
  if (typeof ref !== 'string' || !ref.startsWith('#/')) return schema;
  const target = ref
    .slice(2)
    .split('/')
    .reduce<unknown>((node, part) => (isRecord(node) ? node[part] : undefined), root);
  if (!isRecord(target)) return schema;
  const rest = Object.fromEntries(Object.entries(schema).filter(([key]) => key !== '$ref'));
  return { ...resolved(target, root), ...rest };
}

/** The main type of a schema; `null` beside it only makes the value optional. */
function typeOf(schema: Schema): string {
  const type = schema['type'];
  if (Array.isArray(type)) return String(type.find((t) => t !== 'null') ?? 'string');
  if (typeof type === 'string') return type;
  if (isRecord(schema['properties'])) return 'object';
  return 'string';
}

const properties = (schema: Schema): readonly (readonly [string, Schema])[] =>
  Object.entries(isRecord(schema['properties']) ? schema['properties'] : {}).filter(
    (entry): entry is [string, Schema] => isRecord(entry[1]),
  );

const requiredKeys = (schema: Schema): readonly string[] =>
  Array.isArray(schema['required']) ? schema['required'].map(String) : [];

const numberOf = (v: unknown): number | undefined => (typeof v === 'number' ? v : undefined);

const labelOf = (schema: Schema, key: string): string =>
  typeof schema['title'] === 'string' && schema['title'] ? schema['title'] : key;

const join = (prefix: string, key: string): string => (prefix ? `${prefix}.${key}` : key);

/** The field of a property that holds one value, or `null` for a file. */
function valueField(key: string, label: string, schema: Schema, required: boolean): FieldDef | null {
  const type = typeOf(schema);
  const base = { key, label, required };
  if (Array.isArray(schema['enum'])) {
    const options = schema['enum']
      .filter((v) => v !== null)
      .map((v) => ({ value: String(v), label: String(v) }));
    return { ...base, kind: 'select', options };
  }
  if (type === 'boolean') return { ...base, kind: 'checkbox' };
  if (type === 'integer' || type === 'number') {
    return {
      ...base,
      kind: 'number',
      min: numberOf(schema['minimum']),
      max: numberOf(schema['maximum']),
      step: type === 'integer' ? 1 : undefined,
    };
  }
  if (typeof schema['contentEncoding'] === 'string') return null;
  const format = schema['format'];
  const pattern = typeof schema['pattern'] === 'string' ? schema['pattern'] : '';
  if (format === 'date' || DATE_PATTERN.test(pattern)) return { ...base, kind: 'date' };
  if (format === 'email') return { ...base, kind: 'email' };
  if (format === 'uri') return { ...base, kind: 'url' };
  const maxLength = numberOf(schema['maxLength']);
  const long = pattern === '' && (maxLength === undefined || maxLength > 300);
  return { ...base, kind: long ? 'textarea' : 'text', maxLength };
}

/** The fields of a property under `prefix`: one, several for an object, a repeat for a list. */
function fieldsOf(
  key: string,
  raw: Schema,
  root: Schema,
  required: boolean,
  addLabel: string,
  prefix = '',
): readonly FieldDef[] {
  const schema = resolved(raw, root);
  const path = join(prefix, key);
  const label = labelOf(schema, key);
  const type = typeOf(schema);
  if (type === 'object') {
    const inner = requiredKeys(schema);
    return properties(schema).flatMap(([child, sub]) =>
      fieldsOf(child, sub, root, required && inner.includes(child), addLabel, path),
    );
  }
  if (type === 'array') {
    const item = isRecord(schema['items']) ? resolved(schema['items'], root) : {};
    const fields =
      typeOf(item) === 'object'
        ? fieldsOf('', { ...item, title: label }, root, true, addLabel)
        : [valueField(ITEM, label, item, true)].filter((f): f is FieldDef => f !== null);
    if (!fields.length) return [];
    return [
      {
        key: path,
        label,
        kind: 'repeat',
        fields,
        required,
        min: numberOf(schema['minItems']),
        max: numberOf(schema['maxItems']),
        addLabel,
      },
    ];
  }
  const field = valueField(path, label, schema, required);
  return field ? [field] : [];
}

/** The kit form of a schema; `addLabel` is the text of the row that adds an entry to a list. */
export function schemaForm(schema: JsonSchema, addLabel: string): FormDef {
  const required = requiredKeys(schema);
  const own = properties(schema).map(([key, sub]) => {
    const node = resolved(sub, schema);
    const type = typeOf(node);
    const fields = fieldsOf(key, sub, schema, required.includes(key), addLabel);
    return { key, label: labelOf(node, key), group: type === 'object' || type === 'array', fields };
  });
  const main = own.filter((p) => !p.group).flatMap((p) => p.fields);
  const groups = own
    .filter((p) => p.group && p.fields.length)
    .map((p) => ({ key: p.key, label: p.label, fields: p.fields }));
  return { sections: [...(main.length ? [{ key: MAIN, fields: main }] : []), ...groups] };
}

const read = (data: unknown, path: string): unknown =>
  path.split('.').reduce<unknown>((node, part) => (isRecord(node) ? node[part] : undefined), data);

/** The value of the kit form from the `data` of a document. */
export function formValue(fields: readonly FieldDef[], data: unknown): Record<string, unknown> {
  return Object.fromEntries(
    fields.map((field): [string, unknown] => {
      const v = read(data, field.key);
      if (field.kind === 'repeat') {
        const rows = Array.isArray(v) ? v : [];
        const plain = field.fields.length === 1 && field.fields[0]?.key === ITEM;
        return [field.key, rows.map((row) => (plain ? { [ITEM]: row } : formValue(field.fields, row)))];
      }
      if (field.kind === 'select') return [field.key, v === undefined || v === null ? '' : String(v)];
      if (field.kind === 'checkbox') return [field.key, v === true];
      return [field.key, v ?? (field.kind === 'number' ? null : '')];
    }),
  );
}

const empty = (v: unknown): boolean =>
  v === undefined || v === null || v === '' || (Array.isArray(v) && v.length === 0);

/** A copy of a record with a value at a dot path, with the objects on the way. */
function putAt(target: Data, path: readonly string[], value: unknown): Data {
  const [head = '', ...rest] = path;
  const inner = target[head];
  const next = rest.length ? putAt(isRecord(inner) ? inner : {}, rest, value) : value;
  return { ...target, [head]: next };
}

/** A choice of a schema with numbers gives the number back. */
function choice(field: FieldDef, value: unknown, numeric: ReadonlySet<string>): unknown {
  return numeric.has(field.key) && value !== '' ? Number(value) : value;
}

/**
 * The `data` of a document from the value of the kit form. An empty field stays out, so
 * the service sees no empty text for an optional value. `numeric` names the choices whose
 * values are numbers.
 */
export function formData(
  fields: readonly FieldDef[],
  value: Readonly<Record<string, unknown>>,
  numeric: ReadonlySet<string> = new Set(),
): Record<string, unknown> {
  return fields.reduce<Data>((data, field) => {
    const v = value[field.key];
    const path = field.key.split('.');
    if (field.kind === 'repeat') {
      const rows = Array.isArray(v) ? (v as Data[]) : [];
      const plain = field.fields.length === 1 && field.fields[0]?.key === ITEM;
      const items = rows
        .map((row) => (plain ? row[ITEM] : formData(field.fields, row, numeric)))
        .filter((item) => !empty(item) && !(isRecord(item) && !Object.keys(item).length));
      return items.length ? putAt(data, path, items) : data;
    }
    if (field.kind === 'checkbox') return v === true ? putAt(data, path, true) : data;
    return empty(v) ? data : putAt(data, path, choice(field, v, numeric));
  }, {});
}

/** The keys of the choices whose values are numbers, at any depth of the schema. */
export function numericChoices(schema: JsonSchema): ReadonlySet<string> {
  const walk = (node: Schema, path: string): readonly string[] => {
    const s = resolved(node, schema);
    const type = typeOf(s);
    if (type === 'object') return properties(s).flatMap(([k, sub]) => walk(sub, join(path, k)));
    if (type === 'array' && isRecord(s['items'])) {
      const item = resolved(s['items'], schema);
      return typeOf(item) === 'object'
        ? properties(item).flatMap(([k, sub]) => walk(sub, k))
        : walk(item, ITEM);
    }
    return Array.isArray(s['enum']) && (type === 'integer' || type === 'number') ? [path] : [];
  };
  return new Set(walk(schema, ''));
}

/** Every field of a form, the fields of the sections one after the other. */
export const formFields = (form: FormDef): readonly FieldDef[] =>
  form.sections.flatMap((section) => section.fields);

/**
 * The paths of a schema that a mapping can fill (spec 003310): each value and each list,
 * by its dot path in `data`. A list takes one expression that gives the whole list. A file
 * in base64 is left out, as in the form.
 */
export function mappingPaths(schema: JsonSchema): readonly string[] {
  const walk = (node: Schema, path: string): readonly string[] => {
    const s = resolved(node, schema);
    if (typeOf(s) === 'object') return properties(s).flatMap(([k, sub]) => walk(sub, join(path, k)));
    return path && typeof s['contentEncoding'] !== 'string' ? [path] : [];
  };
  return walk(schema, '');
}
