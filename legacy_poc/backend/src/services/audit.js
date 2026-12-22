import { randomUUID } from 'node:crypto';
export function audit(db, { projectId, actor = 'system', action, entityType, entityId = null, details = {} }) {
  db.prepare(`INSERT INTO audit_log (id,project_id,actor,action,entity_type,entity_id,details_json,created_at) VALUES (?,?,?,?,?,?,?,?)`)
    .run(randomUUID(), projectId, actor, action, entityType, entityId, JSON.stringify(details), new Date().toISOString());
}
