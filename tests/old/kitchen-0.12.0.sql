-- A kitchen that version 0.12.0 made itself, with made-up food. Never change it: it shows that a kitchen of that version still opens
BEGIN TRANSACTION;
CREATE TABLE cooking (recipe TEXT PRIMARY KEY, title TEXT NOT NULL, steps INTEGER NOT NULL, done TEXT NOT NULL DEFAULT '[]', factor REAL NOT NULL DEFAULT 1, started TEXT NOT NULL, at TEXT NOT NULL, finished TEXT, batch INTEGER);
CREATE TABLE event (id INTEGER PRIMARY KEY, at TEXT NOT NULL, batch INTEGER NOT NULL, ingredient TEXT NOT NULL,
  level TEXT NOT NULL CHECK (level IN ('have','low','gone')), place TEXT NOT NULL CHECK (place IN ('fridge','cupboard','freezer')),
  date TEXT, date_kind TEXT CHECK (date_kind IN ('use_by','best_before')), undone INTEGER NOT NULL DEFAULT 0);
INSERT INTO "event" VALUES(1,'2026-12-28T17:55:19',1,'salmon','have','fridge','2026-12-30','use_by',0);
INSERT INTO "event" VALUES(2,'2026-12-28T17:55:19',2,'lemon','low','fridge',NULL,NULL,0);
INSERT INTO "event" VALUES(3,'2026-12-28T17:55:19',3,'rice','have','cupboard',NULL,NULL,0);
INSERT INTO "event" VALUES(4,'2026-12-28T17:55:19',4,'pea','have','freezer',NULL,NULL,0);
INSERT INTO "event" VALUES(5,'2026-12-28T17:55:19',5,'butter','have','fridge',NULL,NULL,0);
INSERT INTO "event" VALUES(6,'2026-12-28T17:55:19',6,'butter','gone','fridge',NULL,NULL,0);
INSERT INTO "event" VALUES(7,'2026-12-28T17:55:19',7,'leek','have','fridge','2027-01-02','best_before',1);
INSERT INTO "event" VALUES(8,'2026-12-28T17:55:19',8,'salmon','low','fridge','2026-12-30','use_by',0);
INSERT INTO "event" VALUES(9,'2026-12-28T17:55:19',8,'lemon','gone','fridge',NULL,NULL,0);
CREATE TABLE idea (id INTEGER PRIMARY KEY, at TEXT NOT NULL, question TEXT NOT NULL, data TEXT NOT NULL);
CREATE TABLE learned (lesson TEXT PRIMARY KEY, day TEXT NOT NULL, recipe TEXT NOT NULL, title TEXT NOT NULL);
INSERT INTO "learned" VALUES('x','2026-12-28','x/made-up','A made-up dish');
CREATE TABLE meal (id INTEGER PRIMARY KEY, day TEXT NOT NULL, recipe TEXT NOT NULL, title TEXT NOT NULL, eaten REAL NOT NULL, servings REAL, rating INTEGER, note TEXT, batch INTEGER, leftovers INTEGER NOT NULL DEFAULT 0);
INSERT INTO "meal" VALUES(1,'2026-12-28','x/made-up','A made-up dish',1.0,2.0,NULL,NULL,8,0);
INSERT INTO "meal" VALUES(2,'2026-12-28','x/other','Another dish',1.0,2.0,NULL,NULL,9,0);
CREATE TABLE meal_item (meal INTEGER NOT NULL REFERENCES meal(id) ON DELETE CASCADE, ingredient TEXT NOT NULL, grams REAL, state TEXT);
INSERT INTO "meal_item" VALUES(1,'salmon',300.0,NULL);
INSERT INTO "meal_item" VALUES(1,'rice',200.0,NULL);
INSERT INTO "meal_item" VALUES(2,'carrot',100.0,NULL);
CREATE TABLE plan (id INTEGER PRIMARY KEY, recipe TEXT NOT NULL, factor REAL NOT NULL DEFAULT 1);
CREATE TABLE saved (recipe TEXT PRIMARY KEY, title TEXT NOT NULL, at TEXT NOT NULL);
INSERT INTO "saved" VALUES('x/made-up','A made-up dish','2026-12-28T17:55:19');
CREATE TABLE setting (key TEXT PRIMARY KEY, value TEXT NOT NULL);
INSERT INTO "setting" VALUES('people','2');
CREATE TABLE shopping (id INTEGER PRIMARY KEY, at TEXT NOT NULL, ingredient TEXT, text TEXT NOT NULL, recipe TEXT, amount TEXT NOT NULL DEFAULT '', bought INTEGER);
COMMIT;
