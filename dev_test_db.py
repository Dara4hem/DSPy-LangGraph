"""Quick test to check Northwind database contents."""
import sqlite3

conn = sqlite3.connect('submission/data/northwind.sqlite')
cursor = conn.cursor()

# Check date range
result = cursor.execute('SELECT MIN(OrderDate), MAX(OrderDate) FROM Orders').fetchone()
print(f'Date range in Orders: {result[0]} to {result[1]}')

# Check Summer 1997 orders
result = cursor.execute('SELECT COUNT(*) FROM Orders WHERE OrderDate BETWEEN "1997-06-01" AND "1997-08-31"').fetchone()
print(f'Orders in Summer 1997 (Jun-Aug): {result[0]}')

# Check a specific query from outputs_hybrid.jsonl - top category in summer 1997
query = """SELECT c.CategoryName AS category, SUM(od.Quantity) AS quantity
FROM "Order Details" od
JOIN Products p ON od.ProductID = p.ProductID
JOIN Categories c ON p.CategoryID = c.CategoryID
JOIN Orders o ON od.OrderID = o.OrderID
WHERE o.OrderDate >= '1997-06-01' AND o.OrderDate < '1998-01-01'
GROUP BY c.CategoryName
ORDER BY quantity DESC
LIMIT 1;"""

result = cursor.execute(query).fetchone()
print(f'\nTop category in Summer 1997: {result}')

# Check AOV for Winter 1997
query2 = """SELECT ROUND(SUM(od.UnitPrice * od.Quantity) / COUNT(DISTINCT o.OrderID), 2) AS AOV
FROM Orders o
JOIN "Order Details" od ON o.OrderID = od.OrderID
JOIN Products p ON od.ProductID = p.ProductID
JOIN Categories c ON p.CategoryID = c.CategoryID
WHERE o.OrderDate >= '1997-12-01' 
  AND o.OrderDate < '1998-01-01'
  AND c.CategoryName IN ('Dairy Products', 'Confections')"""

result = cursor.execute(query2).fetchone()
print(f'\nAOV Winter 1997 (with category filter): {result}')

# Check top 3 products by revenue
query3 = """SELECT 
    p.ProductName AS product,
    SUM(od.UnitPrice * od.Quantity * (1 - od.Discount)) AS revenue
FROM 
    "Order Details" od
JOIN 
    Products p ON od.ProductID = p.ProductID
GROUP BY 
    p.ProductName
ORDER BY 
    revenue DESC
LIMIT 3;"""

results = cursor.execute(query3).fetchall()
print(f'\nTop 3 products by revenue:')
for row in results:
    print(f'  {row[0]}: ${row[1]:.2f}')

conn.close()

