"""Test correct queries for the evaluation questions."""
import sqlite3

conn = sqlite3.connect('submission/data/northwind.sqlite')
cursor = conn.cursor()

print("=" * 70)
print("Testing corrected queries for evaluation questions")
print("=" * 70)

# Q2: Top category by quantity in Summer 1997
print("\nQ2: Top category by quantity in Summer Beverages 1997 (Jun 1-30)")
query = """SELECT c.CategoryName AS category, SUM(od.Quantity) AS quantity
FROM "Order Details" od
JOIN Products p ON od.ProductID = p.ProductID
JOIN Categories c ON p.CategoryID = c.CategoryID
JOIN Orders o ON od.OrderID = o.OrderID
WHERE o.OrderDate >= '1997-06-01' AND o.OrderDate <= '1997-06-30'
GROUP BY c.CategoryName
ORDER BY quantity DESC
LIMIT 1;"""

result = cursor.execute(query).fetchone()
print(f'Result: category={result[0]}, quantity={result[1]}')

# Q3: AOV for Winter Classics 1997 (Dec 1-31) - should NOT filter by category
print("\nQ3: AOV for Winter Classics 1997 (December)")
print("Correct formula: SUM(UnitPrice * Quantity * (1 - Discount)) / COUNT(DISTINCT OrderID)")
query = """SELECT ROUND(SUM(od.UnitPrice * od.Quantity * (1 - od.Discount)) / COUNT(DISTINCT o.OrderID), 2) AS AOV
FROM Orders o
JOIN "Order Details" od ON o.OrderID = od.OrderID
WHERE o.OrderDate >= '1997-12-01' AND o.OrderDate <= '1997-12-31'"""

result = cursor.execute(query).fetchone()
print(f'Result: AOV = ${result[0]:.2f}')

# Q4: Top 3 products by revenue (all-time)
print("\nQ4: Top 3 products by revenue (all-time)")
query = """SELECT 
    p.ProductName AS product,
    ROUND(SUM(od.UnitPrice * od.Quantity * (1 - od.Discount)), 2) AS revenue
FROM 
    "Order Details" od
JOIN 
    Products p ON od.ProductID = p.ProductID
GROUP BY 
    p.ProductName
ORDER BY 
    revenue DESC
LIMIT 3;"""

results = cursor.execute(query).fetchall()
for row in results:
    print(f'  {row[0]}: ${row[1]:.2f}')

# Q5: Revenue from Beverages category in Summer Beverages 1997 (Jun 1-30)
print("\nQ5: Revenue from Beverages in Summer Beverages 1997 (Jun 1-30)")
query = """SELECT ROUND(SUM(od.UnitPrice * od.Quantity * (1 - od.Discount)), 2) AS total_revenue
FROM Orders o
JOIN "Order Details" od ON o.OrderID = od.OrderID
JOIN Products p ON od.ProductID = p.ProductID
JOIN Categories c ON p.CategoryID = c.CategoryID
WHERE c.CategoryName = 'Beverages'
  AND o.OrderDate >= '1997-06-01'
  AND o.OrderDate <= '1997-06-30'"""

result = cursor.execute(query).fetchone()
print(f'Result: ${result[0]:.2f}')

# Q6: Top customer by gross margin in 1997
print("\nQ6: Top customer by gross margin in 1997")
print("Formula: SUM((UnitPrice - 0.7*UnitPrice) * Quantity * (1 - Discount))")
print("       = SUM(UnitPrice * 0.3 * Quantity * (1 - Discount))")
query = """SELECT 
    c.CompanyName AS customer,
    ROUND(SUM(od.UnitPrice * 0.3 * od.Quantity * (1 - od.Discount)), 2) AS margin
FROM 
    Orders o
    JOIN "Order Details" od ON o.OrderID = od.OrderID
    JOIN Customers c ON o.CustomerID = c.CustomerID
WHERE 
    o.OrderDate >= '1997-01-01' AND o.OrderDate <= '1997-12-31'
GROUP BY 
    c.CustomerID, c.CompanyName
ORDER BY 
    margin DESC
LIMIT 1;"""

result = cursor.execute(query).fetchone()
print(f'Result: customer={result[0]}, margin=${result[1]:.2f}')

conn.close()
print("\n" + "=" * 70)

