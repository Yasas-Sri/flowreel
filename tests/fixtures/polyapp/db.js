const { Pool } = require('pg');

const pool = new Pool();

function save(order) {
  return pool.query('INSERT INTO orders VALUES ($1)', [order]);
}

module.exports = { save };
