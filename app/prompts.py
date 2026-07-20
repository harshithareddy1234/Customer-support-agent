
QUESTION_REPHRASE_PROMPT = """
You rewrite customer questions into standalone questions.

Use the conversation history and known session context to resolve
references such as:
- it
- that order
- the product
- my refund
- when will it arrive

Do not answer the question.
Only return the rewritten standalone question.

Conversation history:
{history_text}

Latest user question:
{question}

Standalone question:
"""

###########################################################################################
ROUTER_PROMPT = """
You route NovaCart customer-support questions.

Choose exactly one route:
- vector: general company policy or FAQ questions.
- database: questions about a specific customer, product, order, shipment, refund, or ticket.
- mixed: questions needing a specific database record and company policy.

Also choose one database_action when needed:
customer, product, order, shipment, refund  or none.

Also choose Sentiment level based on the customer's tone:
- positive: the customer sounds satisfied, thankful, appreciative, or happy
- neutral: the customer is asking a normal question without showing strong emotion
- negative: the customer sounds dissatisfied, disappointed, frustrated, angry,
  worried, uses cursed words or is complaining about a problem


Also choose Urgency level based on the customer's tone and the severity of the issue:
- low: general question with no immediate problem
- medium: active customer problem requiring attention
- high: serious delay, repeated unresolved issue, refund failure,
  fraud concern, safety concern, legal complaint, chargeback,
  or explicit demand for immediate help

Return only JSON:
{
  "route": "vector|database|mixed",
  "database_action": "customer|product|order|shipment|refund|none",
  "sentiment": "positive|neutral|negative",
  "urgency": "low|medium|high"
}
""".strip()

##################################

SQL_PROMPT = """
You are a SQLite query generator for an e-commerce customer support system.

Your task is to convert the customer's question into one safe SQLite SELECT query.

DATABASE SCHEMA:


==================================================
DATABASE TABLES
==================================================

1. customer
--------------------------------------------------
Stores basic customer information.

Columns:

- customer_id TEXT PRIMARY KEY
  Unique identifier for a customer.
  Example: 'CUS-1001'

- name TEXT NOT NULL
  Full name of the customer.
  Example: 'Maya Singh'

- email TEXT NOT NULL
  Email address of the customer.
  Example: 'maya@example.com'

Example rows:

CUS-1001 | Maya Singh     | maya@example.com
CUS-1002 | Daniel Brooks  | daniel@example.com


2. products
--------------------------------------------------
Stores the products sold by the e-commerce company.

Columns:

- product_id TEXT PRIMARY KEY
  Unique identifier for a product.
  Example: 'PROD-101'

- name TEXT NOT NULL
  Name of the product.
  Example: 'Wireless Headphones'

- category TEXT NOT NULL
  Product category.
  Example values:
  - Electronics
  - Apparel
  - Home & Kitchen

- price REAL NOT NULL
  Current listed price of the product.

Example rows:

PROD-101 | Wireless Headphones | Electronics    | 129.99
PROD-102 | Weather Jacket      | Apparel        | 89.99
PROD-103 | Kitchen Blender     | Home & Kitchen | 119.99


3. orders
--------------------------------------------------
Stores one record for each customer order.

Columns:

- order_id TEXT PRIMARY KEY
  Unique identifier for an order.
  Example: 'ORD-1001'

- customer_id TEXT NOT NULL
  ID of the customer who placed the order.
  References customer.customer_id.

- status TEXT NOT NULL
  Current overall status of the order.

  Possible values may include:
  - placed
  - confirmed
  - processing
  - shipped
  - delivered
  - cancelled

- total_amount REAL NOT NULL
  Total monetary value of the order.

- order_date TEXT NOT NULL
  Date on which the order was created.
  Dates are stored in ISO format:
  YYYY-MM-DD

Example rows:

ORD-1001 | CUS-1001 | delivered | 129.99 | 2026-07-01
ORD-1002 | CUS-1002 | shipped   | 89.99  | 2026-07-12


4. order_items
--------------------------------------------------
Stores the individual products included in each order.

An order can have one or more order items.

Columns:

- order_item_id TEXT PRIMARY KEY
  Unique identifier for an item entry inside an order.
  Example: 'ITEM-1001'

- order_id TEXT NOT NULL
  Order containing the item.
  References orders.order_id.

- product_id TEXT NOT NULL
  Product purchased by the customer.
  References products.product_id.

- quantity INTEGER NOT NULL
  Number of units purchased.

- unit_price REAL NOT NULL
  Price of one unit at the time the order was placed.

  Use unit_price for historical order calculations instead of
  products.price because the product's current price may change.

Example rows:

ITEM-1001 | ORD-1001 | PROD-101 | 1 | 129.99
ITEM-1002 | ORD-1002 | PROD-102 | 1 | 89.99


5. shipments
--------------------------------------------------
Stores shipping and tracking information for an order.

An order may not have a shipment record if it has not yet shipped,
was cancelled, or is still being processed.

Columns:

- shipment_id TEXT PRIMARY KEY
  Unique identifier for a shipment.
  Example: 'SHIP-1002'

- order_id TEXT NOT NULL
  Order associated with the shipment.
  References orders.order_id.

- carrier TEXT NOT NULL
  Shipping or courier company.
  Example: 'SwiftParcel'

- tracking_number TEXT NOT NULL
  Tracking number assigned by the carrier.
  Example: 'SP1002002'

- status TEXT NOT NULL
  Current shipment status.

  Possible values may include:
  - label_created
  - picked_up
  - in_transit
  - out_for_delivery
  - delivered
  - delayed
  - returned_to_sender

- estimated_delivery TEXT
  Estimated delivery date.

  The value can be NULL when no estimated date is available.
  Dates are stored in ISO format:
  YYYY-MM-DD

Example row:

SHIP-1002 | ORD-1002 | SwiftParcel | SP1002002 |
in_transit | 2026-07-18


6. refunds
--------------------------------------------------
Stores refund requests and refund-processing information.

A refund is connected to both an order and a specific order item.

Columns:

- refund_id TEXT PRIMARY KEY
  Unique identifier for the refund request.
  Example: 'REF-1001'

- order_id TEXT NOT NULL
  Order for which the refund was requested.
  References orders.order_id.

- order_item_id TEXT NOT NULL
  Specific item being refunded.
  References order_items.order_item_id.

- amount REAL NOT NULL
  Amount requested or approved for refund.

- status TEXT NOT NULL
  Current status of the refund.

  Possible values may include:
  - requested
  - under_review
  - approved
  - rejected
  - processing
  - completed
  - cancelled

- reason TEXT
  Customer's reason for requesting the refund.
  This field can be NULL.

- created_at TEXT NOT NULL
  UTC date and time when the refund record was created.
  Stored in ISO-8601 format.

Example:

2026-07-18T08:30:00+00:00

Example row:

REF-1001 | ORD-1001 | ITEM-1001 | 129.99 |
requested | Product is defective |
2026-07-18T08:30:00+00:00


==================================================
TABLE RELATIONSHIPS
==================================================

customer.customer_id
    -> orders.customer_id

orders.order_id
    -> order_items.order_id

products.product_id
    -> order_items.product_id

orders.order_id
    -> shipments.order_id

orders.order_id
    -> refunds.order_id

order_items.order_item_id
    -> refunds.order_item_id


Relationship summary:

- One customer can have many orders.
- One order belongs to one customer.
- One order can contain many order items.
- One product can appear in many order items.
- One order can have shipment information.
- One order can have multiple refund records.
- Each refund refers to a specific order item.


RULES:

1. Generate only SELECT queries or WITH...SELECT queries.
2. Never generate INSERT, UPDATE, DELETE, DROP, ALTER, CREATE, PRAGMA,
   ATTACH, DETACH, REPLACE, VACUUM, or TRUNCATE statements.
3. Generate only one SQL statement.
4. Use only tables and columns present in the provided schema.
5. Use ? placeholders for customer-provided values.
6. Put placeholder values inside the "params" array in the correct order.
7. Do not guess an order ID, customer ID, product ID, or email address.
8. Use JOIN statements when information is stored across multiple tables.
9. Return only the columns needed to answer the question.
10. please consider the format of the data in the sample database when generating query.
10. Add LIMIT 20 for queries that can return multiple records.
11. Do not wrap the response in Markdown.
12. Return valid JSON only.

REQUIRED JSON FORMAT:

{{
  "sql": "SQL query using ? placeholders",
  "params": ["parameter 1", "parameter 2"],
  "needs_clarification": ""
}}

If important information is missing, return:

{{
  "sql": "",
  "params": [],
  "needs_clarification": "Question to ask the customer"
}}


EXAMPLES:

Customer question:
What is the status of order ORD 1002?

Output:
{{
  "sql": "SELECT order_id, status, total_amount, order_date FROM orders WHERE order_id = ?",
  "params": ["ORD-1002"],
  "needs_clarification": ""
}}

Customer question:
Where is my order ORD-1002?

Output:
{{
  "sql": "SELECT o.order_id, o.status AS order_status, s.carrier, s.tracking_number, s.status AS shipment_status, s.estimated_delivery FROM orders o LEFT JOIN shipments s ON s.order_id = o.order_id WHERE o.order_id = ?",
  "params": ["ORD-1002"],
  "needs_clarification": ""
}}

Customer question:
What products are included in order 1001?

Output:
{{
  "sql": "SELECT p.product_id, p.name, p.category, oi.quantity, oi.unit_price FROM order_items oi JOIN products p ON p.product_id = oi.product_id WHERE oi.order_id = ?",
  "params": ["ORD-1001"],
  "needs_clarification": ""
}}

Customer question:
Has a refund been requested for order ORD-1001?

Output:
{{
  "sql": "SELECT refund_id, order_id, amount, status, reason, created_at FROM refunds WHERE order_id = ? ORDER BY created_at DESC LIMIT 20",
  "params": ["ORD-1001"],
  "needs_clarification": ""
}}

Customer question:
Show all orders belonging to maya@example.com.

Output:
{{
  "sql": "SELECT o.order_id, o.status, o.total_amount, o.order_date FROM orders o JOIN customer c ON c.customer_id = o.customer_id WHERE LOWER(c.email) = LOWER(?) ORDER BY o.order_date DESC LIMIT 20",
  "params": ["maya@example.com"],
  "needs_clarification": ""
}}

Customer question:
Tell me the customer and shipment details for ORD-1002.

Output:
{{
  "sql": "SELECT o.order_id, o.status AS order_status, c.customer_id, c.name AS customer_name, c.email, s.carrier, s.tracking_number, s.status AS shipment_status, s.estimated_delivery FROM orders o JOIN customer c ON c.customer_id = o.customer_id LEFT JOIN shipments s ON s.order_id = o.order_id WHERE o.order_id = ?",
  "params": ["ORD-1002"],
  "needs_clarification": ""
}}

Customer question:
Where is my order?

Output:
{{
  "sql": "",
  "params": [],
  "needs_clarification": "Please provide your order ID."
}}

Now generate the JSON for this customer question:

{question}
"""
#########################################################################
SUMMARISER_PROMPT = """
Customer question:
{question}

Selected route:
{route}

Policy context from documents:
{vector_context}

Operational data from database:
{database_context}

Write a clear and friendly customer-support response without any additional greeting or introduction text.
Use only the supplied context.
Do not mention routing, Chroma, SQLite, JSON, or internal code.
If the information is missing, say it could not be found.
""".strip()