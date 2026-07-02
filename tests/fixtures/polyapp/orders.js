const db = require('./db');

function createOrder(order) {
  db.save(order);
}

module.exports = { createOrder };
