import uvicorn
from fastapi import FastAPI, Depends, HTTPException, status
from sqlalchemy import Column, Integer, String, create_engine
from sqlalchemy.orm import sessionmaker, declarative_base, Session
from starlette.requests import Request
from starlette.responses import HTMLResponse
from starlette.templating import Jinja2Templates

from fastapi.security import HTTPBasic, HTTPBasicCredentials
from pydantic import BaseModel, Field, ValidationError
from fastapi import Form
import secrets
from typing import Annotated
from fastapi import Form
from starlette.responses import RedirectResponse
import bcrypt
import os

security = HTTPBasic()
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SQLALCHEMY_DATABASE_URL = f"sqlite:///{os.path.join(BASE_DIR, 'store.db')}"
engine = create_engine(
 SQLALCHEMY_DATABASE_URL,
connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False,
autoflush=False, bind=engine)
Base = declarative_base()

app = FastAPI()
templates = Jinja2Templates(directory="c:/Users/Yan/Desktop/logika/Kids_Site/templates")

class Kid(Base):
    __tablename__ = "kids"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, index=True)
    age = Column(Integer, index=True)
    taken_home = Column(Integer, index=True)
Base.metadata.create_all(bind=engine)


class User(Base):
    __tablename__ = "users"
    username = Column(String, primary_key=True, index=True)
    password = Column(String, index=True)
Base.metadata.create_all(bind=engine)


class UserLogin(BaseModel):
    username: str
    password: str

class KidCreate(BaseModel):
    name: str
    age: int = Field(..., ge=3, le=11, description="Вік повинен бути від 3 до 11")
    taken_home: bool

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def get_db_u():
    db_u = SessionLocal()
    try:
        yield db_u
    finally:
        db_u.close()     

def check_admin(credentials: HTTPBasicCredentials = Depends(security), db: Session = Depends(get_db_u)):
    db_user = db.query(User).filter(User.username == "main_admin").first()
    if db_user and bcrypt.checkpw(credentials.password.encode('utf-8'), db_user.password):
        return db_user.username
    
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Incorrect username or password for admin access",
        headers={"WWW-Authenticate": "Basic"},
    )
    

def check_credentials(credentials: HTTPBasicCredentials = Depends(security),  db: Session = Depends(get_db_u)):
    user = db.query(User).filter(User.username == credentials.username).first()
    
    if user and bcrypt.checkpw(credentials.password.encode('utf-8'), user.password):
        return user.username

    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Incorrect username or password",
        headers={"WWW-Authenticate": "Basic"},
    )
    
   

@app.post("/users/")
def create_user(user: UserLogin, db: Session = Depends(get_db_u), Depend=Depends(check_admin)):  
    if user.username == "main_admin":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Username 'main_admin' is reserved and cannot be used.",
        )
    db_user = User(username = user.username, password=bcrypt.hashpw(user.password.encode('utf-8'), bcrypt.gensalt()))
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    
    return db_user

@app.get("/users/")
def read_users(db: Session = Depends(get_db_u), Depend=Depends(check_admin)):
    users = db.query(User).all()
    return users



@app.get("/add-kid", response_class=HTMLResponse)
def add_kid_form(request: Request, Depend=Depends(check_credentials)):
    return templates.TemplateResponse("add_kid.html", {"request": request})

@app.post("/submit-kid")
def submit_kid(request: Request,name: str = Form(...),age: int = Form(...),taken_home: bool = Form(False),  
               db: Session = Depends(get_db),Depend=Depends(check_credentials)):
    
    try:
        kid_data = KidCreate(name=name, age=age, taken_home=taken_home)
    except ValidationError as e:
        error_messages = [err["msg"] for err in e.errors()]
        return templates.TemplateResponse(
            "add_kid.html",
            {
                "request": request,
                "error_messages": error_messages,
                "name": name,
                "age": age,
                "taken_home": taken_home
            },
            status_code=422
        )


    kid = Kid(name=kid_data.name, age=kid_data.age, taken_home=int(kid_data.taken_home))
    db.add(kid)
    db.commit()
    return RedirectResponse("/", status_code=303)


@app.get("/kids/")
def read_kids(db: Session = Depends(get_db), Depend=Depends(check_credentials)):
    kids = db.query(Kid).all()
    return kids

@app.get("/")
def read_root(request: Request, db: Session = Depends(get_db)):
    kids = db.query(Kid).all()
    return templates.TemplateResponse("index.html", {"request": request, "kids": kids})

'''@app.patch("/kids/{kid_id}")
def update_kid(kid_id: int, taken_home: bool = True , db: Session = Depends(get_db), Depend=Depends(check_credentials)):
    db_kid = db.query(Kid).filter(Kid.id == kid_id).first()
    if db_kid:
        db_kid.taken_home = taken_home
        db.commit()
        db.refresh(db_kid)
    else:
        print("[❌] Дитину не знайдено")''' #Стара версія зміни статусу


@app.post("/kids/{kid_id}/toggle")
def toggle_taken_home(kid_id: int, db: Session = Depends(get_db), Depend=Depends(check_credentials)):
    kid = db.query(Kid).filter(Kid.id == kid_id).first()
    if not kid:
        raise HTTPException(status_code=404, detail="Дитина не знайдена")
    kid.taken_home = 0 if kid.taken_home else 1
    db.commit()
    return RedirectResponse("/", status_code=303)


'''@app.delete("/kids/{kid_id}")
def delete_kid(kid_id: int, db: Session = Depends(get_db) , Depend=Depends(check_credentials)):
    db_kid = db.query(Kid).filter(Kid.id == kid_id).first()
    if db_kid:
        db.delete(db_kid)
        db.commit()
        return {"message": "Kid deleted successfully"}
    else:
        print("[❌] Дитину не знайдено")''' #Стара версія видалення дитини

@app.post("/kids/{kid_id}/delete")
def delete_kid_form(kid_id: int, db: Session = Depends(get_db), Depend=Depends(check_credentials)):
    kid = db.query(Kid).filter(Kid.id == kid_id).first()
    if not kid:
        raise HTTPException(status_code=404, detail="Дитина не знайдена")
    db.delete(kid)
    db.commit()
    return RedirectResponse("/", status_code=303)

#save

uvicorn.run(app)