"""Idempotent synthetic expansion; never overwrites original records."""
import random
from datetime import date,timedelta
from contextlib import closing
from database import get_connection

def expand():
    rng=random.Random(42); today=date.today()
    families=[('Laptop','Acer','Aspire'),('Monitor','LG','UltraView'),('Headphones','JBL','Studio'),('Tablet','Lenovo','Tab'),('Accessories','Anker','Connect'),('Smartphone','Motorola','Edge')]
    with closing(get_connection()) as c, c:
        for i in range(21,1002):
            if i==999: continue
            cat,brand,model=families[(i-21)%len(families)]; pid=f'P{i:03d}'; stock=rng.randrange(0,81)
            c.execute('INSERT OR IGNORE INTO products VALUES (?,?,?,?,?,?,?,?)',(pid,f'{brand} {model} Demo {i}',cat,brand,rng.randrange(25,1500),'Black',rng.choice([12,24]),stock))
            c.execute('INSERT OR IGNORE INTO inventory(product_id,available_stock) VALUES (?,?)',(pid,stock))
        for i in range(11,501):
            c.execute('INSERT OR IGNORE INTO customers VALUES (?,?,?,?)',(f'C{i:03d}',f'Synthetic Customer {i}',f'demo{i}@example.invalid',f'DEMO-{i:04d}'))
        for i in range(1060,4045):
            status=rng.choice(['Delivered','Processing','Shipped','Delayed','Cancelled']); ordered=today-timedelta(days=rng.randrange(7,180)); delivered=ordered+timedelta(days=3) if status=='Delivered' else None
            c.execute('INSERT OR IGNORE INTO orders VALUES (?,?,?,?,?,?,?,?)',(f'CT-{i}',f'C{rng.randrange(11,501):03d}',f'P{rng.randrange(21,1002):03d}',rng.randrange(1,4),str(ordered),status,str(delivered) if delivered else None,'Paid' if status=='Delivered' else 'Pending'))
        for i in range(6,101):
            c.execute('INSERT OR IGNORE INTO promotions VALUES (?,?,?,?,?)',(f'V2-{i}',f'P{i+20:03d}',rng.choice([5,10,15,20]),int(i%4!=0),str(today+timedelta(days=30 if i%4 else -30))))
        c.execute('CREATE INDEX IF NOT EXISTS idx_orders_customer ON orders(customer_id)')
        for table in ['products','customers','orders','promotions']:
            print(table,c.execute(f'SELECT COUNT(*) FROM {table}').fetchone()[0])
if __name__=='__main__': expand()
