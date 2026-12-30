import { test } from 'node:test';
import assert from 'node:assert/strict';
import { DatabaseSync } from 'node:sqlite';
import { questionBank } from '../../src/data/questionBank.js';

const questions = questionBank.filter((q) => q.category === 'SQL & Data Wrangling');
const run = (setup, query) => {
  const db = new DatabaseSync(':memory:');
  db.exec(setup);
  const rows = db.prepare(query).all();
  db.close();
  return rows;
};
const show = (rows) => [Object.keys(rows[0]), ...rows.map((r) => Object.values(r).map((v) => v ?? 'NULL'))]
  .map((row) => row.join(' | ')).join('\n');

test('every SQL question has sample data, and most suit the entry level', () => {
  assert.ok(questions.length >= 5);
  assert.ok(questions.every((q) => q.sql));
  assert.ok(questions.filter((q) => q.level === 'Entry / Mid').length >= 3);
});

for (const { id, title, sql } of questions.filter((q) => !q.sql.dialect)) {
  test(`${id} gives the result it shows: ${title}`, () => {
    assert.equal(show(run(sql.setup, sql.query)), sql.result);
  });
}

test('the mistakes that the questions describe really happen on their sample data', () => {
  const setup = (id) => questions.find((q) => q.id === id).sql.setup;
  // RANK keeps both rows of the shipment with two updates at one time.
  assert.equal(run(setup('qb_31'), `SELECT * FROM (SELECT s.*, RANK() OVER (
    PARTITION BY shipment_id ORDER BY updated_at DESC) AS r FROM shipment_status s) t WHERE r = 1`).length, 4);
  // Two payments and three parcels make six rows, so 100 turns into 300.
  assert.deepEqual({ ...run(setup('qb_33'), `SELECT COUNT(*) AS n, SUM(amount) AS paid FROM orders o
    JOIN payments p ON p.order_id = o.order_id JOIN parcels c ON c.order_id = o.order_id WHERE o.order_id = 1`)[0] }, { n: 6, paid: 300 });
  assert.equal(run(setup('qb_34'), 'SELECT name FROM customers WHERE customer_id NOT IN (SELECT customer_id FROM tickets)').length, 0);
  assert.deepEqual(run(setup('qb_35'), `SELECT SUM(amount) OVER (PARTITION BY account ORDER BY booked_on) AS balance
    FROM bookings WHERE booked_on = '2026-03-05'`).map((r) => r.balance), [20, 20]);
});
