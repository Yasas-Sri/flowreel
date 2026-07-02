from fastapi import FastAPI

app = FastAPI()


@app.post("/score")
def score(order):
    return {"risk": 0.1}
