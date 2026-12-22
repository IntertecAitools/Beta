import Database from 'better-sqlite3';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
const here = path.dirname(fileURLToPath(import.meta.url));
const dbPath = path.resolve(process.env.DATABASE_PATH || './data/beta-poc.sqlite');
fs.mkdirSync(path.dirname(dbPath), { recursive: true });
export const db = new Database(dbPath);
db.pragma('journal_mode = WAL');
db.exec(fs.readFileSync(path.join(here, 'schema.sql'), 'utf8'));

// Forward-compatible migration for databases created by the earlier starter ZIP.
const scheduleColumns = db.pragma('table_info(schedule_lines)').map(column => column.name);
if (!scheduleColumns.includes('source_drawing_item_id')) {
  db.exec('ALTER TABLE schedule_lines ADD COLUMN source_drawing_item_id TEXT REFERENCES drawing_items(id)');
}
db.exec('CREATE UNIQUE INDEX IF NOT EXISTS idx_schedule_source_takeoff ON schedule_lines(source_drawing_item_id) WHERE source_drawing_item_id IS NOT NULL');

// Forward-compatible costing and customer quotation line migrations.
const costingColumns = db.pragma('table_info(costing_lines)').map(column => column.name);
if (!costingColumns.includes('schedule_line_id')) db.exec('ALTER TABLE costing_lines ADD COLUMN schedule_line_id TEXT REFERENCES schedule_lines(id)');
if (!costingColumns.includes('unit')) db.exec('ALTER TABLE costing_lines ADD COLUMN unit TEXT');
db.exec('DROP INDEX IF EXISTS idx_costing_schedule_line');
db.exec('CREATE UNIQUE INDEX IF NOT EXISTS idx_costing_handoff_schedule_line ON costing_lines(handoff_id, schedule_line_id) WHERE schedule_line_id IS NOT NULL');
const quoteLineColumns = db.pragma('table_info(quotation_lines)').map(column => column.name);
if (!quoteLineColumns.includes('unit')) db.exec('ALTER TABLE quotation_lines ADD COLUMN unit TEXT');
