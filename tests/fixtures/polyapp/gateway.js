const express = require('express');
const orders = require('./orders');

const app = express();

app.post('/orders', (req, res) => {
  orders.createOrder(req.body);
  res.sendStatus(201);
});

async function scoreOrder(order) {
  await fetch('https://fraud.internal/score', { method: 'POST', body: order });
}

module.exports = { scoreOrder };
