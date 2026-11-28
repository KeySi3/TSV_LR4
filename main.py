from fastapi import FastAPI, Depends, HTTPException, status
import os
from pydantic import BaseModel, Field
from typing import List, Optional
from database import lifespan, get_db
from motor.motor_asyncio import AsyncIOMotorDatabase

app = FastAPI(lifespan=lifespan)

class TaskCreate(BaseModel):
    """
    Pydantic-модель для валидации данных при создании новой задачи.

    :param owner_id: Идентификатор владельца задачи
    :param task_name: Наименование задачи
    """
    owner_id: int = Field(gt=0)
    task_name: str = Field(min_length=1, max_length=120)


class TaskRead(BaseModel):
    """
    Pydantic-модель для валидации возвращаемых данных о задаче.

    :param task_id: Уникальный идентификатор задачи
    :param owner_id: Идентификатор владельца задачи
    :param task_name: Наименование задачи
    """
    task_id: int = Field(gt=0)
    owner_id: int = Field(gt=0)
    task_name: str = Field(min_length=1, max_length=120)


class TaskUpdate(BaseModel):
    """
    Pydantic-модель для валидации возвращаемых обновленных данных о задаче.
    """
    owner_id: int = Field(gt=0)
    task_name: str = Field(min_length=1, max_length=120)

@app.get("/tasks", response_model=List[TaskRead])
async def get_all_tasks(owner_id: Optional[int] = None, db: AsyncIOMotorDatabase = Depends(get_db)):
    """
    Возвращает список всех сохранённых задач с возможностью фильтрации по владельцу.
    """
    query = {}
    if owner_id is not None:
        if owner_id <= 0:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Некорректные данные: ID задачи должен быть положительным числом"
            )
        query["owner_id"] = owner_id
    cursor = db["tasks"].find(query, {"_id": 0})
    return await cursor.to_list()


@app.get("/tasks/{task_id}", response_model=TaskRead)
async def get_task_by_id(task_id: int, db: AsyncIOMotorDatabase = Depends(get_db)):
    """
    Осуществляет поиск и возврат конкретной задачи по её идентификатору.
    """
    task = await db["tasks"].find_one({"task_id": task_id}, {"_id": 0})
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Задача с ID {task_id} не найдена"
        )
    return task


@app.post("/tasks", response_model=TaskRead)
async def post_task(data: TaskCreate, db: AsyncIOMotorDatabase = Depends(get_db)):
    """
    Создаёт новую задачу, присваивает уникальный идентификатор и сохраняет её в БД.
    """
    last_task = await db["tasks"].find_one(sort=[("task_id", -1)])
    new_id = (last_task["task_id"] + 1) if last_task else 1
    new_task = {
        "task_id": new_id,
        **data.model_dump()
    }
    await db["tasks"].insert_one(new_task)
    #new_task.pop("_id", None)
    return new_task


@app.patch("/tasks/{task_id}", response_model=TaskRead)
async def update_task(task_id: int, data: TaskUpdate,db: AsyncIOMotorDatabase = Depends(get_db)):
    """
    Обновляет данные задачи по её идентификатору.
    """
    update_data = data.model_dump()
    if not update_data:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Не переданы данные для обновления"
        )

    updated_task = await db["tasks"].find_one_and_update(
        {"task_id": task_id},
        {"$set": update_data},
        projection={"_id": 0},
    )
    if not updated_task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Задача с ID {task_id} не найдена"
        )
    return updated_task


@app.delete("/tasks/{task_id}")
async def delete_task(task_id: int, db: AsyncIOMotorDatabase = Depends(get_db)):
    """
    Удаляет задачу из БД по её идентификатору.
    """
    result = await db["tasks"].delete_one({"task_id": task_id})
    if result.deleted_count == 0:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Задача с ID {task_id} не найдена"
        )
    return None
