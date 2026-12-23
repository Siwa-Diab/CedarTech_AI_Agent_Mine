"""Bounded local read-only API benchmark; not an LLM load test."""
import argparse,time,statistics,json,concurrent.futures,requests
from enterprise import headers
from dotenv import load_dotenv
load_dotenv()

def run(users,requests_count):
    auth=headers()
    if not auth and __import__("os").getenv("CEDARTECH_SECURE_MODE")=="1":
        import getpass
        from enterprise import login
        token=login(input("Username: "),getpass.getpass("Password: "))
        if not token: raise ValueError("Invalid credentials")
        auth={"Authorization":"Bearer "+token}
    def call(i):
        start=time.perf_counter()
        try: ok=requests.get('http://127.0.0.1:8000/inventory/P001',headers=auth,timeout=5).status_code==200
        except requests.RequestException: ok=False
        return time.perf_counter()-start,ok
    start=time.perf_counter()
    with concurrent.futures.ThreadPoolExecutor(max_workers=users) as pool: results=list(pool.map(call,range(requests_count)))
    times=sorted(t for t,_ in results); elapsed=time.perf_counter()-start
    return {'concurrency':users,'requests':requests_count,'throughput_rps':requests_count/elapsed,'median_seconds':statistics.median(times),'p95_seconds':times[min(len(times)-1,(95*len(times)+99)//100-1)],'errors':sum(not ok for _,ok in results)}
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--users',type=int,default=10);p.add_argument('--requests',type=int,default=100);a=p.parse_args(); assert 1<=a.users<=100 and 1<=a.requests<=10000; print(json.dumps(run(a.users,a.requests),indent=2))
