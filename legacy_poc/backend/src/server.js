import 'dotenv/config';
import express from 'express';
import cors from 'cors';
import helmet from 'helmet';
import multer from 'multer';
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import { execFile as execFileCallback } from 'node:child_process';
import { promisify } from 'node:util';
import { fileURLToPath } from 'node:url';
import { randomUUID } from 'node:crypto';
import { db } from './db/database.js';
import { audit } from './services/audit.js';
import { calculateLineCost, calculateQuotation, calculateSpares } from './modules/uc3/calculations.js';
import { matchScheduleLine } from './modules/uc2/matching.js';
import { filterProducts } from './modules/uc1b/filter.js';
import { allocateCustomerLines } from './modules/uc3/customer-pricing.js';
import { validateUploadName, validateDxfExtractionDocument } from './modules/uc1a/file-policy.js';

const app = express();
const execFile = promisify(execFileCallback);
const backendDir = path.dirname(fileURLToPath(import.meta.url));
const dxfExtractor = path.resolve(backendDir, '../../drawing-engine/extract_dxf.py');
const dwgConverter = path.resolve(backendDir, '../../drawing-engine/convert_dwg.py');
const cadMapping = path.resolve(process.env.CAD_SYMBOL_MAPPING || path.resolve(backendDir, '../../drawing-engine/cad_symbol_mapping.example.json'));
const pdfExtractor = path.resolve(backendDir, '../../drawing-engine/extract_pdf.py');
const spreadsheetReader = path.resolve(backendDir, '../../drawing-engine/read_spreadsheet.py');
const scheduleExporter = path.resolve(backendDir, '../../drawing-engine/export_schedule_review.py');
app.use(helmet()); app.use(cors({ origin: process.env.FRONTEND_ORIGIN || 'http://localhost:5173' })); app.use(express.json({ limit: '2mb' }));
const uploadDir = path.resolve(process.env.UPLOAD_DIR || './storage/uploads'); fs.mkdirSync(uploadDir, { recursive: true });
const upload = multer({ dest: uploadDir, limits: { fileSize: Number(process.env.MAX_UPLOAD_MB || 50) * 1024 * 1024 }, fileFilter: (_req, file, cb) => { try { validateUploadName(file.originalname); cb(null, true); } catch (error) { cb(error); } } });
const now = () => new Date().toISOString();
const fail = (res, e, status = 400) => res.status(status).json({ error: e.message || 'Request failed' });

app.get('/api/health', (_req,res) => res.json({ status:'ok', service:'beta-poc-api', time:now() }));
app.get('/api/projects', (_req,res) => res.json(db.prepare('SELECT * FROM projects ORDER BY created_at DESC').all()));
app.post('/api/projects', (req,res) => {
  try { const { code, name, customer = '' } = req.body; if (!code || !name) throw new Error('code and name are required');
    const id=randomUUID(); db.prepare('INSERT INTO projects(id,code,name,customer,created_at) VALUES(?,?,?,?,?)').run(id,code,name,customer,now()); audit(db,{projectId:id,action:'PROJECT_CREATED',entityType:'project',entityId:id,details:{code,name}}); res.status(201).json(db.prepare('SELECT * FROM projects WHERE id=?').get(id));
  } catch(e) { fail(res,e); }
});
app.get('/api/projects/:id/summary', (req,res) => {
  const p=db.prepare('SELECT * FROM projects WHERE id=?').get(req.params.id); if(!p) return res.status(404).json({error:'Project not found'});
  const count=(table)=>db.prepare(`SELECT COUNT(*) n FROM ${table} WHERE project_id=?`).get(p.id).n;
  res.json({project:p,documents:count('documents'),drawingItems:count('drawing_items'),productSelections:count('product_selections'),selectionRequests:count('selection_requests'),scheduleLines:count('schedule_lines'),handoffs:count('handoffs'),quotations:count('quotations')});
});
app.post('/api/projects/:id/documents', upload.single('file'), (req,res) => {
  try { const p=db.prepare('SELECT id FROM projects WHERE id=?').get(req.params.id); if(!p) throw new Error('Project not found'); if(!req.file) throw new Error('file is required');
    const hash=crypto.createHash('sha256').update(fs.readFileSync(req.file.path)).digest('hex'); const id=randomUUID(); const stage=req.body.stage || 'UC1A'; if(!['UC1A','UC1B','UC2','UC3'].includes(stage)) throw new Error('stage must be UC1A, UC1B, UC2 or UC3');
    db.prepare('INSERT INTO documents(id,project_id,filename,stored_path,mime_type,sha256,stage,uploaded_at) VALUES(?,?,?,?,?,?,?,?)').run(id,p.id,req.file.originalname,req.file.path,req.file.mimetype,hash,stage,now()); audit(db,{projectId:p.id,action:'DOCUMENT_UPLOADED',entityType:'document',entityId:id,details:{filename:req.file.originalname,stage,sha256:hash}}); res.status(201).json({id,filename:req.file.originalname,sha256:hash,stage});
  } catch(e) { fail(res,e); }
});
app.get('/api/projects/:id/documents', (req,res) => res.json(db.prepare('SELECT id,filename,mime_type,sha256,stage,uploaded_at FROM documents WHERE project_id=? ORDER BY uploaded_at DESC').all(req.params.id)));
app.post('/api/projects/:id/documents/:documentId/extract-dxf', async (req,res) => {
  try {
    const document = db.prepare('SELECT * FROM documents WHERE id=? AND project_id=?').get(req.params.documentId, req.params.id);
    validateDxfExtractionDocument(document);
    const absoluteUploadDir = path.resolve(uploadDir) + path.sep;
    const sourcePath = path.resolve(document.stored_path);
    if (!sourcePath.startsWith(absoluteUploadDir) || !fs.existsSync(sourcePath)) throw new Error('Stored drawing file is unavailable or outside the upload directory');
    const { stdout } = await execFile(process.env.PYTHON_BIN || 'python', [dxfExtractor, sourcePath, cadMapping], { maxBuffer: 20 * 1024 * 1024, timeout: 120000 });
    const result = JSON.parse(stdout);
    const id = randomUUID();
    db.prepare('INSERT INTO drawing_extractions(id,document_id,project_id,source_sha256,extractor_version,result_json,created_at) VALUES(?,?,?,?,?,?,?)').run(id, document.id, document.project_id, document.sha256, result.extractor_version, JSON.stringify(result), now());
    audit(db, { projectId: document.project_id, action: 'DXF_INVENTORY_EXTRACTED', entityType: 'drawing_extraction', entityId: id, details: { documentId: document.id, entityCount: result.modelspace_entity_count, extractorVersion: result.extractor_version, classificationStatus: result.classification_status } });
    res.status(201).json({ id, documentId: document.id, sourceSha256: document.sha256, ...result });
  } catch(e) { fail(res, e, e.message?.includes('not found') ? 404 : 422); }
});
app.post('/api/projects/:id/documents/:documentId/extract-dwg', async (req,res) => {
  const convertedDir = path.resolve(uploadDir, '../converted', randomUUID());
  let convertedPath;
  try {
    const document = db.prepare('SELECT * FROM documents WHERE id=? AND project_id=?').get(req.params.documentId, req.params.id);
    if (!document) throw new Error('Document not found');
    if (document.stage !== 'UC1A' || path.extname(document.filename).toLowerCase() !== '.dwg') throw new Error('Only UC1A DWG documents can use the DWG converter');
    const safeDir = path.resolve(uploadDir) + path.sep;
    const sourcePath = path.resolve(document.stored_path);
    if (!sourcePath.startsWith(safeDir) || !fs.existsSync(sourcePath)) throw new Error('Stored DWG is unavailable or outside the upload directory');
    fs.mkdirSync(convertedDir, { recursive: true });
    const { stdout: convertedStdout } = await execFile(process.env.PYTHON_BIN || 'python', [dwgConverter, sourcePath, convertedDir, ...(process.env.ODA_FILE_CONVERTER ? [process.env.ODA_FILE_CONVERTER] : [])], { maxBuffer: 5 * 1024 * 1024, timeout: 210000 });
    convertedPath = path.resolve(convertedStdout.trim());
    const convertedRoot = convertedDir + path.sep;
    if (!convertedPath.startsWith(convertedRoot) || !fs.existsSync(convertedPath)) throw new Error('DWG converter returned an invalid output path');
    const { stdout } = await execFile(process.env.PYTHON_BIN || 'python', [dxfExtractor, convertedPath, cadMapping], { maxBuffer: 20 * 1024 * 1024, timeout: 120000 });
    const result = JSON.parse(stdout);
    result.source_format = 'DWG';
    result.conversion = 'ODA_FILE_CONVERTER_TO_DXF';
    const id = randomUUID();
    db.prepare('INSERT INTO drawing_extractions(id,document_id,project_id,source_sha256,extractor_version,result_json,created_at) VALUES(?,?,?,?,?,?,?)').run(id, document.id, document.project_id, document.sha256, result.extractor_version, JSON.stringify(result), now());
    audit(db, { projectId: document.project_id, action: 'DWG_CONVERTED_AND_INVENTORIED', entityType: 'drawing_extraction', entityId: id, details: { documentId: document.id, entityCount: result.modelspace_entity_count, mappingRulesLoaded: result.mapping_rules_loaded } });
    res.status(201).json({ id, documentId: document.id, sourceSha256: document.sha256, ...result });
  } catch(e) { fail(res, e, e.message?.includes('not found') ? 404 : 422); }
  finally { if (fs.existsSync(convertedDir)) fs.rmSync(convertedDir, { recursive: true, force: true }); }
});

app.get('/api/projects/:id/documents/:documentId/extractions', (req,res) => {
  const rows = db.prepare('SELECT id,document_id,source_sha256,extractor_version,result_json,created_at FROM drawing_extractions WHERE document_id=? AND project_id=? ORDER BY created_at DESC').all(req.params.documentId, req.params.id);
  res.json(rows.map(row => ({ ...row, result: JSON.parse(row.result_json) })));
});
app.get('/api/projects/:id/drawing-items', (req,res) => res.json(db.prepare('SELECT * FROM drawing_items WHERE project_id=?').all(req.params.id)));
app.post('/api/projects/:id/drawing-items', (req,res) => {
  try {
    const {sourceRef,symbolKey,description,quantity,unit,confidence,documentId}=req.body;
    const projectRow=db.prepare('SELECT id FROM projects WHERE id=?').get(req.params.id);
    if(!projectRow)throw new Error('Project not found');
    if(!String(description||'').trim()||!Number.isFinite(Number(quantity))||Number(quantity)<=0)throw new Error('description and positive quantity are required');
    if(confidence!==undefined&&confidence!==null&&(!Number.isFinite(Number(confidence))||Number(confidence)<0||Number(confidence)>1))throw new Error('confidence must be between 0 and 1');
    if(documentId){const source=db.prepare('SELECT id,stage FROM documents WHERE id=? AND project_id=?').get(documentId,req.params.id);if(!source||source.stage!=='UC1A')throw new Error('Source document must be a UC1A document in this project');}
    const id=randomUUID();
    db.prepare('INSERT INTO drawing_items(id,project_id,document_id,source_ref,symbol_key,description,quantity,unit,confidence) VALUES(?,?,?,?,?,?,?,?,?)').run(id,req.params.id,documentId||null,sourceRef||null,symbolKey||null,String(description).trim(),Number(quantity),unit||null,confidence??null);
    audit(db,{projectId:req.params.id,action:'DRAWING_ITEM_ADDED',entityType:'drawing_item',entityId:id,details:{documentId:documentId||null,symbolKey:symbolKey||null,quantity:Number(quantity)}});
    res.status(201).json({id,review_status:'PENDING'});
  } catch(e) { fail(res,e); }
});
app.post('/api/drawing-items/:id/review', (req,res) => {
  try { const {decision,reviewer}=req.body; if(!['APPROVED','REJECTED'].includes(decision)) throw new Error('decision must be APPROVED or REJECTED'); const item=db.prepare('SELECT * FROM drawing_items WHERE id=?').get(req.params.id); if(!item) throw new Error('Drawing item not found'); if(item.review_status!=='PENDING') throw new Error('Only pending take-off items can be reviewed');
    db.prepare('UPDATE drawing_items SET review_status=?,reviewed_by=?,reviewed_at=? WHERE id=?').run(decision,reviewer||'engineer',now(),item.id); audit(db,{projectId:item.project_id,actor:reviewer||'engineer',action:`DRAWING_ITEM_${decision}`,entityType:'drawing_item',entityId:item.id}); res.json({status:decision});
  } catch(e) { fail(res,e); }
});
app.post('/api/projects/:id/schedule-lines', (req,res) => {
  try { const {lines=[]}=req.body; if(!Array.isArray(lines)||!lines.length) throw new Error('lines must be a non-empty array'); const erp=db.prepare('SELECT code,description FROM erp_items WHERE project_id=?').all(req.params.id); const insert=db.prepare('INSERT INTO schedule_lines(id,project_id,source_row,description,item_code,unit,quantity,mapped_erp_code,mapping_status,spares_quantity,reconciled_quantity) VALUES(?,?,?,?,?,?,?,?,?,?,?)'); const tx=db.transaction(()=>lines.map((l)=>{ if(!l.description||!Number.isFinite(Number(l.quantity))||Number(l.quantity)<0) throw new Error('Each line needs description and non-negative quantity'); const match=matchScheduleLine({itemCode:l.itemCode},erp); const spares=calculateSpares(Number(l.quantity),Number(l.sparesPct??0)); const id=randomUUID(); insert.run(id,req.params.id,l.sourceRow??null,l.description,l.itemCode??null,l.unit??null,l.quantity,match.erpCode,match.status==='MATCHED_EXACT'?'APPROVED':'REVIEW_REQUIRED',spares,Number(l.quantity)+spares); return id; })); const ids=tx(); db.prepare("UPDATE handoffs SET status='STALE' WHERE project_id=? AND from_stage='UC2' AND to_stage='UC3' AND status='READY'").run(req.params.id); audit(db,{projectId:req.params.id,action:'SCHEDULE_IMPORTED',entityType:'schedule',details:{lineCount:ids.length}}); res.status(201).json({created:ids.length,ids});
  } catch(e) { fail(res,e); }
});
app.post('/api/schedule-lines/:id/mapping', (req,res) => {
  try { const {erpCode,reviewer}=req.body; if(!erpCode) throw new Error('erpCode is required'); const line=db.prepare('SELECT * FROM schedule_lines WHERE id=?').get(req.params.id); if(!line) throw new Error('Schedule line not found'); if(line.mapping_status==='APPROVED') throw new Error('Schedule line is already mapped and approved'); const item=db.prepare('SELECT code FROM erp_items WHERE project_id=? AND code=?').get(line.project_id,erpCode); if(!item) throw new Error('ERP code is not present in this project item master'); db.prepare("UPDATE schedule_lines SET mapped_erp_code=?,mapping_status='APPROVED' WHERE id=?").run(erpCode,line.id); audit(db,{projectId:line.project_id,actor:reviewer||'reviewer',action:'ERP_MAPPING_APPROVED',entityType:'schedule_line',entityId:line.id,details:{erpCode}}); res.json({status:'APPROVED',erpCode});
  } catch(e) { fail(res,e); }
});
app.post('/api/projects/:id/handoffs', (req,res) => {
  try { const {fromStage,toStage,payload={}}=req.body; if(!fromStage||!toStage) throw new Error('fromStage and toStage required'); if(fromStage==='UC2'&&toStage==='UC3'){ const total=db.prepare('SELECT COUNT(*) n FROM schedule_lines WHERE project_id=?').get(req.params.id).n; if(!total) throw new Error('At least one schedule line is required before UC2→UC3 handoff'); const pending=db.prepare("SELECT COUNT(*) n FROM schedule_lines WHERE project_id=? AND mapping_status!='APPROVED'").get(req.params.id).n; if(pending) throw new Error(`${pending} schedule mappings require approval before UC2→UC3 handoff`); }
    const version=(db.prepare('SELECT COALESCE(MAX(version),0)+1 v FROM handoffs WHERE project_id=? AND from_stage=? AND to_stage=?').get(req.params.id,fromStage,toStage)).v; const id=randomUUID(); db.prepare('INSERT INTO handoffs(id,project_id,from_stage,to_stage,version,status,payload_json,created_at) VALUES(?,?,?,?,?,?,?,?)').run(id,req.params.id,fromStage,toStage,version,'READY',JSON.stringify(payload),now()); audit(db,{projectId:req.params.id,action:'HANDOFF_CREATED',entityType:'handoff',entityId:id,details:{fromStage,toStage,version}}); res.status(201).json({id,version,status:'READY'});
  } catch(e) { fail(res,e); }
});
app.post('/api/projects/:id/quotations', (_req,res) => res.status(410).json({error:'Direct subtotal quotation creation is disabled. Create an approved UC2 handoff, save costing lines, then use /quotations/from-costing.'}));

app.post('/api/quotations/:id/submit', (req,res) => { const q=db.prepare('SELECT * FROM quotations WHERE id=?').get(req.params.id); if(!q) return res.status(404).json({error:'Quotation not found'}); if(q.status!=='DRAFT') return res.status(409).json({error:'Only draft quotations can be submitted'}); db.prepare("UPDATE quotations SET status='PENDING_APPROVAL',submitted_at=? WHERE id=?").run(now(),q.id); audit(db,{projectId:q.project_id,action:'QUOTATION_SUBMITTED',entityType:'quotation',entityId:q.id}); res.json({status:'PENDING_APPROVAL'}); });
app.post('/api/quotations/:id/decision', (req,res) => { try { const {decision,approver,note=''}=req.body; if(!['APPROVED','REJECTED'].includes(decision)) throw new Error('decision must be APPROVED or REJECTED'); const q=db.prepare('SELECT * FROM quotations WHERE id=?').get(req.params.id); if(!q) throw new Error('Quotation not found'); if(q.status!=='PENDING_APPROVAL') throw new Error('Quotation is not awaiting approval'); db.prepare('UPDATE quotations SET status=?,decided_by=?,decided_at=?,decision_note=? WHERE id=?').run(decision,approver||'approver',now(),note,q.id); audit(db,{projectId:q.project_id,actor:approver||'approver',action:`QUOTATION_${decision}`,entityType:'quotation',entityId:q.id,details:{note}}); res.json({status:decision}); } catch(e) { fail(res,e); } });
app.get('/api/projects/:id/audit', (req,res) => res.json(db.prepare('SELECT * FROM audit_log WHERE project_id=? ORDER BY created_at DESC').all(req.params.id)));

// UC1A: selectable PDF text extraction. No symbol recognition is inferred.
app.post('/api/projects/:id/documents/:documentId/extract-pdf', async (req,res) => {
  try {
    const d=db.prepare('SELECT * FROM documents WHERE id=? AND project_id=?').get(req.params.documentId,req.params.id);
    if(!d) throw new Error('Document not found');
    if(d.stage!=='UC1A') throw new Error('Only UC1A documents can use the PDF drawing extractor');
    if(path.extname(d.filename).toLowerCase()!=='.pdf') throw new Error('Only PDF files can use this extractor');
    const safeDir=path.resolve(uploadDir)+path.sep, source=path.resolve(d.stored_path);
    if(!source.startsWith(safeDir)||!fs.existsSync(source)) throw new Error('Stored PDF is unavailable');
    const {stdout}=await execFile(process.env.PYTHON_BIN||'python',[pdfExtractor,source],{maxBuffer:30*1024*1024,timeout:120000});
    const result=JSON.parse(stdout); const id=randomUUID();
    db.prepare('INSERT INTO drawing_extractions(id,document_id,project_id,source_sha256,extractor_version,result_json,created_at) VALUES(?,?,?,?,?,?,?)').run(id,d.id,d.project_id,d.sha256,result.extractor_version,JSON.stringify(result),now());
    audit(db,{projectId:d.project_id,action:'PDF_TEXT_EXTRACTED',entityType:'drawing_extraction',entityId:id,details:{pageCount:result.page_count,characters:result.total_characters}});
    res.status(201).json({id,documentId:d.id,sourceSha256:d.sha256,...result});
  } catch(e){fail(res,e,422);}
});

// Small CSV reader supporting quoted cells and escaped quotes.
function parseCsv(text){
 const rows=[]; let row=[],cell='',quoted=false;
 for(let i=0;i<text.length;i++){const c=text[i]; if(quoted){if(c==='"'&&text[i+1]==='"'){cell+='"';i++;}else if(c==='"')quoted=false;else cell+=c;}else if(c==='"')quoted=true;else if(c===','){row.push(cell);cell='';}else if(c==='\n'){row.push(cell.replace(/\r$/,''));if(row.some(x=>x.trim()))rows.push(row);row=[];cell='';}else cell+=c;}
 row.push(cell.replace(/\r$/,''));if(row.some(x=>x.trim()))rows.push(row); if(!rows.length)return[];
 const headers=rows.shift().map(x=>x.replace(/^\uFEFF/,'').trim().toLowerCase().replace(/[\s-]+/g,'_'));
 return rows.map(r=>Object.fromEntries(headers.map((h,i)=>[h,(r[i]??'').trim()])));
}
const num=(v)=>v===''||v===undefined||v===null?null:Number(v);
async function readTabularRows(file){const ext=path.extname(file.originalname).toLowerCase();if(ext==='.csv')return parseCsv(fs.readFileSync(file.path,'utf8'));if(ext==='.xlsx'){const {stdout}=await execFile(process.env.PYTHON_BIN||'python',[spreadsheetReader,file.path],{maxBuffer:20*1024*1024,timeout:60000});return JSON.parse(stdout);}throw new Error('Use CSV or XLSX. Legacy XLS is not supported by this POC.');}
app.post('/api/projects/:id/erp-items/import',upload.single('file'),async (req,res)=>{
 try{const p=db.prepare('SELECT id FROM projects WHERE id=?').get(req.params.id);if(!p)throw new Error('Project not found');if(!req.file)throw new Error('CSV file is required');
 const rows=await readTabularRows(req.file);if(!rows.length)throw new Error('CSV has no data rows');
 const insert=db.prepare('INSERT INTO erp_items(id,project_id,code,description,unit,unit_rate,source_file,created_at) VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(project_id,code) DO UPDATE SET description=excluded.description,unit=excluded.unit,unit_rate=excluded.unit_rate,source_file=excluded.source_file');
 let count=0;const tx=db.transaction(()=>rows.forEach(r=>{const code=r.code||r.item_code||r.product_code;const desc=r.description||r.item_description||code;if(!code||!desc)throw new Error('ERP CSV requires code/item_code and description columns');const rate=num(r.unit_rate||r.rate);if(rate!==null&&rate<0)throw new Error(`ERP item ${code} has a negative unit rate`);insert.run(randomUUID(),p.id,code,desc,r.unit||null,num(r.unit_rate||r.rate),req.file.originalname,now());count++;}));tx();audit(db,{projectId:p.id,action:'ERP_CATALOG_IMPORTED',entityType:'erp_catalog',details:{count,file:req.file.originalname}});res.status(201).json({imported:count});
 }catch(e){fail(res,e);}finally{if(req.file?.path&&fs.existsSync(req.file.path))fs.unlinkSync(req.file.path);}
});
app.get('/api/projects/:id/erp-items', (req,res)=>res.json(db.prepare('SELECT code,description,unit,unit_rate FROM erp_items WHERE project_id=? ORDER BY code').all(req.params.id)));

// UC1B: catalogue-driven deterministic filtering and ranking. All limits are supplied by the engineer.
app.post('/api/projects/:id/product-catalog/import',upload.single('file'),async (req,res)=>{
 try{const p=db.prepare('SELECT id FROM projects WHERE id=?').get(req.params.id);if(!p)throw new Error('Project not found');if(!req.file)throw new Error('CSV file is required');const rows=await readTabularRows(req.file);if(!rows.length)throw new Error('CSV has no data rows');
 const insert=db.prepare('INSERT INTO product_catalog(id,project_id,product_code,description,airflow_min,airflow_max,max_velocity,nc_rating,max_pressure_drop,throw_min,throw_max,source_file,created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(project_id,product_code) DO UPDATE SET description=excluded.description,airflow_min=excluded.airflow_min,airflow_max=excluded.airflow_max,max_velocity=excluded.max_velocity,nc_rating=excluded.nc_rating,max_pressure_drop=excluded.max_pressure_drop,throw_min=excluded.throw_min,throw_max=excluded.throw_max,source_file=excluded.source_file');
 let count=0;const tx=db.transaction(()=>rows.forEach(r=>{const code=r.product_code||r.code;const desc=r.description||r.product_description||code;if(!code||!desc)throw new Error('Catalogue requires product_code/code and description');const metrics={airflow_min:num(r.airflow_min),airflow_max:num(r.airflow_max),max_velocity:num(r.max_velocity),nc_rating:num(r.nc_rating||r.nc),max_pressure_drop:num(r.max_pressure_drop||r.pressure_drop),throw_min:num(r.throw_min),throw_max:num(r.throw_max)};for(const [label,value] of Object.entries(metrics))if(value!==null&&value<0)throw new Error(`Catalogue product ${code}: ${label} cannot be negative`);if(metrics.airflow_min!==null&&metrics.airflow_max!==null&&metrics.airflow_min>metrics.airflow_max)throw new Error(`Catalogue product ${code}: airflow_min cannot exceed airflow_max`);if(metrics.throw_min!==null&&metrics.throw_max!==null&&metrics.throw_min>metrics.throw_max)throw new Error(`Catalogue product ${code}: throw_min cannot exceed throw_max`);insert.run(randomUUID(),p.id,code,desc,metrics.airflow_min,metrics.airflow_max,metrics.max_velocity,metrics.nc_rating,metrics.max_pressure_drop,metrics.throw_min,metrics.throw_max,req.file.originalname,now());count++;}));tx();audit(db,{projectId:p.id,action:'PRODUCT_CATALOG_IMPORTED',entityType:'product_catalog',details:{count}});res.status(201).json({imported:count});
 }catch(e){fail(res,e);}finally{if(req.file?.path&&fs.existsSync(req.file.path))fs.unlinkSync(req.file.path);}
});
app.get('/api/projects/:id/product-catalog',(req,res)=>res.json(db.prepare('SELECT * FROM product_catalog WHERE project_id=? ORDER BY product_code').all(req.params.id)));
app.post('/api/projects/:id/performance-curves/import',upload.single('file'),async (req,res)=>{
 try{
  const projectRow=db.prepare('SELECT id FROM projects WHERE id=?').get(req.params.id);
  if(!projectRow)throw new Error('Project not found');
  if(!req.file)throw new Error('CSV or XLSX performance-curve file is required');
  const rows=await readTabularRows(req.file);
  if(!rows.length)throw new Error('Performance-curve file has no data rows');
  const insert=db.prepare('INSERT INTO product_performance_points(id,project_id,product_code,airflow,velocity,nc_rating,pressure_drop,throw,source_file,created_at) VALUES(?,?,?,?,?,?,?,?,?,?) ON CONFLICT(project_id,product_code,airflow) DO UPDATE SET velocity=excluded.velocity,nc_rating=excluded.nc_rating,pressure_drop=excluded.pressure_drop,throw=excluded.throw,source_file=excluded.source_file');
  let count=0;
  const tx=db.transaction(()=>rows.forEach((row,index)=>{
   const productCode=row.product_code||row.code;
   const airflowValue=num(row.airflow);
   if(!productCode||airflowValue===null||airflowValue<=0)throw new Error(`Curve row ${index+2} requires product_code and positive airflow`);
   if(!db.prepare('SELECT 1 FROM product_catalog WHERE project_id=? AND product_code=?').get(req.params.id,productCode))throw new Error(`Curve row ${index+2} references unknown catalogue product ${productCode}`);
   const velocity=num(row.velocity),nc=num(row.nc_rating||row.nc),pressureDrop=num(row.pressure_drop||row.max_pressure_drop),throwValue=num(row.throw||row.throw_value);
   for(const [label,value] of [['velocity',velocity],['nc_rating',nc],['pressure_drop',pressureDrop],['throw',throwValue]])if(value!==null&&value<0)throw new Error(`Curve row ${index+2}: ${label} cannot be negative`);
   if([velocity,nc,pressureDrop,throwValue].every(value=>value===null))throw new Error(`Curve row ${index+2} must contain at least one performance metric`);
   insert.run(randomUUID(),req.params.id,productCode,airflowValue,velocity,nc,pressureDrop,throwValue,req.file.originalname,now());count++;
  }));
  tx();audit(db,{projectId:req.params.id,action:'PRODUCT_PERFORMANCE_CURVES_IMPORTED',entityType:'product_performance_curve',details:{count,file:req.file.originalname}});res.status(201).json({imported:count});
 }catch(e){fail(res,e);}finally{if(req.file?.path&&fs.existsSync(req.file.path))fs.unlinkSync(req.file.path);}
});
app.get('/api/projects/:id/product-performance-points',(req,res)=>res.json(db.prepare('SELECT * FROM product_performance_points WHERE project_id=? ORDER BY product_code,airflow').all(req.params.id)));
app.post('/api/projects/:id/selection-requests',(req,res)=>{
 try{const {sourceRef,description,airflow,maxVelocity,maxNc,maxPressureDrop,minThrow,maxThrow}=req.body;if(!String(description||'').trim()||!Number.isFinite(Number(airflow))||Number(airflow)<=0)throw new Error('description and positive airflow are required');for(const [label,value] of Object.entries({maxVelocity,maxNc,maxPressureDrop,minThrow,maxThrow})){const parsed=num(value);if(parsed!==null&&parsed<0)throw new Error(`${label} must be non-negative`);}if(num(minThrow)!==null&&num(maxThrow)!==null&&num(minThrow)>num(maxThrow))throw new Error('minThrow cannot exceed maxThrow');const id=randomUUID();db.prepare('INSERT INTO selection_requests(id,project_id,source_ref,description,airflow,max_velocity,max_nc,max_pressure_drop,min_throw,max_throw,created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?)').run(id,req.params.id,sourceRef||null,description,airflow,num(maxVelocity),num(maxNc),num(maxPressureDrop),num(minThrow),num(maxThrow),now());
 const products=db.prepare('SELECT * FROM product_catalog WHERE project_id=?').all(req.params.id);for(const product of products)product.curve_points=db.prepare('SELECT airflow,velocity,nc_rating,pressure_drop,throw FROM product_performance_points WHERE project_id=? AND product_code=? ORDER BY airflow').all(req.params.id,product.product_code);const scored=filterProducts(products,{airflow:Number(airflow),maxVelocity,maxNc,maxPressureDrop,minThrow,maxThrow}).map(({product,reasons})=>({p:product,reasons}));
 const save=db.prepare('INSERT INTO selection_results(id,request_id,product_code,score,reasons_json,status) VALUES(?,?,?,?,?,?)');const suggestions=scored.map(({p,reasons})=>({id:randomUUID(),productCode:p.product_code,description:p.description,reasons}));const tx=db.transaction(()=>suggestions.forEach(x=>save.run(x.id,id,x.productCode,1,JSON.stringify(x.reasons),'SUGGESTED')));tx();audit(db,{projectId:req.params.id,action:'PRODUCTS_SUGGESTED',entityType:'selection_request',entityId:id,details:{suggestions:suggestions.length}});res.status(201).json({requestId:id,suggestions,status:'ENGINEER_REVIEW_REQUIRED'});
 }catch(e){fail(res,e);}
});
app.get('/api/projects/:id/selection-requests',(req,res)=>res.json(db.prepare('SELECT * FROM selection_requests WHERE project_id=? ORDER BY created_at DESC').all(req.params.id)));
app.get('/api/selection-requests/:id/results',(req,res)=>res.json(db.prepare('SELECT * FROM selection_results WHERE request_id=? ORDER BY score DESC,product_code').all(req.params.id)));
app.get('/api/projects/:id/schedule-lines',(req,res)=>res.json(db.prepare('SELECT * FROM schedule_lines WHERE project_id=? ORDER BY source_row,rowid').all(req.params.id)));
app.get('/api/projects/:id/handoffs',(req,res)=>res.json(db.prepare('SELECT * FROM handoffs WHERE project_id=? ORDER BY created_at DESC').all(req.params.id)));
app.post('/api/selection-results/:id/review',(req,res)=>{try{const {decision,reviewer}=req.body;if(!['APPROVED','REJECTED'].includes(decision))throw new Error('decision must be APPROVED or REJECTED');const row=db.prepare('SELECT r.*,q.project_id FROM selection_results r JOIN selection_requests q ON q.id=r.request_id WHERE r.id=?').get(req.params.id);if(!row)throw new Error('Suggestion not found');if(row.status!=='SUGGESTED')throw new Error('Only suggested products can be reviewed');db.prepare('UPDATE selection_results SET status=?,reviewed_by=?,reviewed_at=? WHERE id=?').run(decision,reviewer||'engineer',now(),row.id);audit(db,{projectId:row.project_id,actor:reviewer||'engineer',action:`PRODUCT_SUGGESTION_${decision}`,entityType:'selection_result',entityId:row.id});res.json({status:decision});}catch(e){fail(res,e);}});

// UC2 schedule CSV import. Exact item-code matches are suggested; no fuzzy match is auto-approved.
app.post('/api/projects/:id/schedule-import',upload.single('file'),async (req,res)=>{
 try{const p=db.prepare('SELECT id FROM projects WHERE id=?').get(req.params.id);if(!p)throw new Error('Project not found');if(!req.file)throw new Error('CSV file is required');const rows=await readTabularRows(req.file);if(!rows.length)throw new Error('CSV has no data rows');const erp=db.prepare('SELECT code,description FROM erp_items WHERE project_id=?').all(p.id);
 const insert=db.prepare('INSERT INTO schedule_lines(id,project_id,source_row,description,item_code,unit,quantity,mapped_erp_code,mapping_status,spares_quantity,reconciled_quantity) VALUES(?,?,?,?,?,?,?,?,?,?,?)');let created=0;const tx=db.transaction(()=>rows.forEach((r,i)=>{const desc=r.description||r.item_description;const qty=num(r.quantity||r.qty);if(!desc||qty===null||qty<0)throw new Error(`Invalid schedule row ${i+2}: description and non-negative quantity required`);const itemCode=r.item_code||r.itemcode||null;const match=matchScheduleLine({itemCode},erp);const sparePct=num(r.spares_pct)??0;const spare=calculateSpares(qty,sparePct);insert.run(randomUUID(),p.id,i+2,desc,itemCode,r.unit||r.uom||null,qty,match.erpCode,match.status==='MATCHED_EXACT'?'APPROVED':'REVIEW_REQUIRED',spare,qty+spare);created++;}));tx();db.prepare("UPDATE handoffs SET status='STALE' WHERE project_id=? AND from_stage='UC2' AND to_stage='UC3' AND status='READY'").run(p.id);audit(db,{projectId:p.id,action:'SCHEDULE_CSV_IMPORTED',entityType:'schedule',details:{created,file:req.file.originalname}});res.status(201).json({created});
 }catch(e){fail(res,e);}finally{if(req.file?.path&&fs.existsSync(req.file.path))fs.unlinkSync(req.file.path);}
});
app.post('/api/projects/:id/schedule-from-takeoff',(req,res)=>{try{const approved=db.prepare("SELECT * FROM drawing_items WHERE project_id=? AND review_status='APPROVED' ORDER BY rowid").all(req.params.id);if(!approved.length)throw new Error('No engineer-approved UC1A take-off items are available');const erp=db.prepare('SELECT code,description FROM erp_items WHERE project_id=?').all(req.params.id);const insert=db.prepare('INSERT INTO schedule_lines(id,project_id,source_row,source_drawing_item_id,description,item_code,unit,quantity,mapped_erp_code,mapping_status,spares_quantity,reconciled_quantity) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)');let created=0,skipped=0;const tx=db.transaction(()=>approved.forEach((item,i)=>{const exists=db.prepare('SELECT id FROM schedule_lines WHERE source_drawing_item_id=?').get(item.id);if(exists){skipped++;return;}const match=matchScheduleLine({itemCode:item.symbol_key},erp);insert.run(randomUUID(),req.params.id,i+1,item.id,item.description,item.symbol_key,item.unit,item.quantity,match.erpCode,match.status==='MATCHED_EXACT'?'APPROVED':'REVIEW_REQUIRED',0,item.quantity);created++;}));tx();if(created>0)db.prepare("UPDATE handoffs SET status='STALE' WHERE project_id=? AND from_stage='UC2' AND to_stage='UC3' AND status='READY'").run(req.params.id);audit(db,{projectId:req.params.id,action:'SCHEDULE_CREATED_FROM_APPROVED_TAKEOFF',entityType:'schedule',details:{created,skipped}});res.status(201).json({created,skipped});}catch(e){fail(res,e);}});
app.get('/api/projects/:id/schedule-review.xlsx',async (req,res)=>{const exportDir=path.resolve('./storage/exports');fs.mkdirSync(exportDir,{recursive:true});const output=path.join(exportDir,`${randomUUID()}.xlsx`);try{await execFile(process.env.PYTHON_BIN||'python',[scheduleExporter,path.resolve(process.env.DATABASE_PATH||'./data/beta-poc.sqlite'),req.params.id,output],{timeout:60000});res.download(output,`beta-schedule-review-${req.params.id}.xlsx`,()=>{if(fs.existsSync(output))fs.unlinkSync(output);});}catch(e){if(fs.existsSync(output))fs.unlinkSync(output);fail(res,e,422);}});
app.get('/api/projects/:id/schedule-summary',(req,res)=>{const rows=db.prepare('SELECT mapping_status,COUNT(*) lines,SUM(quantity) quantity,SUM(spares_quantity) spares,SUM(reconciled_quantity) total FROM schedule_lines WHERE project_id=? GROUP BY mapping_status').all(req.params.id);res.json(rows);});

// UC3: persist costing lines against an approved UC2 handoff; build quotation from stored line totals.
app.post('/api/projects/:id/costing-lines',(req,res)=>{
 try{
  const {handoffId,lines=[]}=req.body;
  if(!handoffId||!Array.isArray(lines)||!lines.length)throw new Error('handoffId and non-empty lines are required');
  const h=db.prepare("SELECT * FROM handoffs WHERE id=? AND project_id=? AND from_stage='UC2' AND to_stage='UC3' AND status='READY'").get(handoffId,req.params.id);
  if(!h)throw new Error('Valid UC2 to UC3 handoff is required');
  if(db.prepare('SELECT COUNT(*) n FROM costing_lines WHERE handoff_id=?').get(handoffId).n)throw new Error('Costing already exists for this handoff. Create a new UC2 handoff version for revisions.');
  const totalSchedule=db.prepare('SELECT COUNT(*) n FROM schedule_lines WHERE project_id=?').get(req.params.id).n;
  const schedule=db.prepare("SELECT * FROM schedule_lines WHERE project_id=? AND mapping_status='APPROVED' ORDER BY source_row,rowid").all(req.params.id);
  if(schedule.length!==totalSchedule)throw new Error('Every current UC2 schedule line must be approved before costing');
  if(lines.length!==schedule.length)throw new Error(`Costing must contain exactly ${schedule.length} approved schedule lines`);
  const byId=new Map(schedule.map(row=>[row.id,row]));
  const seen=new Set();
  const insert=db.prepare('INSERT INTO costing_lines(id,project_id,handoff_id,schedule_line_id,item_code,description,unit,quantity,unit_rate,supplier_discount_pct,customs_pct,line_cost) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)');
  const tx=db.transaction(()=>lines.map(l=>{
   const scheduleLine=byId.get(l.scheduleLineId);
   if(!scheduleLine||seen.has(l.scheduleLineId))throw new Error('Each approved schedule line must be included exactly once in costing');
   seen.add(l.scheduleLineId);
   if(scheduleLine.mapped_erp_code!==l.itemCode)throw new Error(`ERP item code does not match approved schedule line ${scheduleLine.source_row??scheduleLine.id}`);
   const quantity=Number(l.quantity),unitRate=Number(l.unitRate),discount=Number(l.supplierDiscountPct??0),customs=Number(l.customsPct??0);
   if(quantity!==Number(scheduleLine.reconciled_quantity))throw new Error(`Costing quantity must equal reconciled schedule quantity for ${scheduleLine.description}`);
   if(!Number.isFinite(unitRate)||unitRate<=0)throw new Error(`A positive unit rate is required for ${l.itemCode}`);
   if(!Number.isFinite(discount)||discount<0||discount>100)throw new Error('Supplier discount must be between 0 and 100');
   if(!Number.isFinite(customs)||customs<0)throw new Error('Customs percentage must be non-negative');
   const lineCost=calculateLineCost({quantity,unitRate,supplierDiscountPct:discount,customsPct:customs});
   const id=randomUUID();
   insert.run(id,req.params.id,handoffId,scheduleLine.id,l.itemCode,scheduleLine.description,scheduleLine.unit,quantity,unitRate,discount,customs,lineCost);
   return {id,scheduleLineId:scheduleLine.id,lineCost};
  }));
  const saved=tx();audit(db,{projectId:req.params.id,action:'COSTING_LINES_SAVED',entityType:'costing',details:{count:saved.length,handoffId}});res.status(201).json({saved});
 }catch(e){fail(res,e);}
});
app.get('/api/projects/:id/costing-lines',(req,res)=>res.json(db.prepare('SELECT * FROM costing_lines WHERE project_id=? ORDER BY rowid').all(req.params.id)));
app.post('/api/projects/:id/quotations/from-costing',(req,res)=>{
 try{
  const {handoffId,marginPct,termsAmount=0}=req.body;
  if(!handoffId)throw new Error('handoffId is required');
  const handoff=db.prepare("SELECT * FROM handoffs WHERE id=? AND project_id=? AND from_stage='UC2' AND to_stage='UC3' AND status='READY'").get(handoffId,req.params.id);
  if(!handoff)throw new Error('UC2 handoff is stale or unavailable; create a new handoff after schedule review');
  const lines=db.prepare('SELECT * FROM costing_lines WHERE project_id=? AND handoff_id=? ORDER BY rowid').all(req.params.id,handoffId);
  const totalSchedule=db.prepare('SELECT COUNT(*) n FROM schedule_lines WHERE project_id=?').get(req.params.id).n;
  const schedule=db.prepare("SELECT * FROM schedule_lines WHERE project_id=? AND mapping_status='APPROVED'").all(req.params.id);
  if(schedule.length!==totalSchedule)throw new Error('Every current UC2 schedule line must be approved before quotation');
  if(!lines.length)throw new Error('No costing lines exist for this handoff');
  if(lines.length!==schedule.length||lines.some(line=>!schedule.some(row=>row.id===line.schedule_line_id)))throw new Error('Costing does not exactly cover the approved UC2 schedule');
  const subtotal=lines.reduce((a,x)=>a+x.line_cost,0);
  const calc=calculateQuotation({subtotalCost:subtotal,marginPct:Number(marginPct),termsAmount:Number(termsAmount)});
  const version=db.prepare('SELECT COALESCE(MAX(version),0)+1 v FROM quotations WHERE project_id=?').get(req.params.id).v;
  const id=randomUUID();
  const tx=db.transaction(()=>{
   db.prepare('INSERT INTO quotations(id,project_id,version,status,subtotal_cost,margin_pct,selling_price,terms_amount,total_amount,created_at) VALUES(?,?,?,?,?,?,?,?,?,?)').run(id,req.params.id,version,'DRAFT',calc.subtotalCost,marginPct,calc.sellingPrice,calc.termsAmount,calc.totalAmount,now());
   const insert=db.prepare('INSERT INTO quotation_lines(id,quotation_id,item_code,description,quantity,unit,unit_rate,line_total) VALUES(?,?,?,?,?,?,?,?)');
   const customerLines=allocateCustomerLines(lines,calc.sellingPrice);
   for(const line of customerLines) insert.run(randomUUID(),id,line.itemCode,line.description,line.quantity,line.unit,line.unitRate,line.lineTotal);
  });
  tx();audit(db,{projectId:req.params.id,action:'QUOTATION_CREATED_FROM_COSTING',entityType:'quotation',entityId:id,details:{version,handoffId,...calc}});res.status(201).json({id,version,status:'DRAFT',...calc});
 }catch(e){fail(res,e);}
});
app.get('/api/projects/:id/quotations',(req,res)=>res.json(db.prepare('SELECT * FROM quotations WHERE project_id=? ORDER BY version DESC').all(req.params.id)));
app.get('/api/quotations/:id/customer-csv',(req,res)=>{
 const q=db.prepare('SELECT * FROM quotations WHERE id=?').get(req.params.id);
 if(!q)return res.status(404).json({error:'Quotation not found'});
 if(q.status!=='APPROVED')return res.status(409).json({error:'Only approved quotations can be exported'});
 const lines=db.prepare('SELECT item_code,description,quantity,unit,unit_rate,line_total FROM quotation_lines WHERE quotation_id=? ORDER BY rowid').all(q.id);
 const rows=[['Item code','Description','Quantity','Unit','Customer unit rate','Customer line total'],...lines.map(line=>[line.item_code,line.description,line.quantity,line.unit,line.unit_rate,line.line_total]),['Terms / additional charges','','','','',q.terms_amount],['Quotation total','','','','',q.total_amount]];
 const csv=rows.map(r=>r.map(v=>'"'+String(v??'').replace(/"/g,'""')+'"').join(',')).join('\r\n');
 res.setHeader('Content-Type','text/csv');res.setHeader('Content-Disposition',`attachment; filename="quotation-${q.version}-customer.csv"`);res.send(csv);
});

app.use((err,_req,res,_next)=>res.status(err.code==='LIMIT_FILE_SIZE'?413:(err.message?.startsWith('Unsupported file type')?400:500)).json({error:err.message||'Internal server error'}));
const port=Number(process.env.PORT||4000); app.listen(port,()=>console.log(`Beta POC API listening on http://localhost:${port}`));
