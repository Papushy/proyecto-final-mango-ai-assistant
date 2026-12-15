from datetime import date

from fastapi import Request

from app.services.model.chat_model import ChatModel
from app.services.model.training_reader import TrainingReader
from app.services.model.training_writer import TrainingWriter
from app.services.model.usage_store import UsageStore


def get_chat_model(request: Request) -> ChatModel:
    return request.app.state.chat_model


def get_training_reader(request: Request) -> TrainingReader:
    return request.app.state.training_reader


def get_training_writer(request: Request) -> TrainingWriter:
    return request.app.state.training_writer


def get_today(request: Request) -> date:
    return request.app.state.today()


def get_usage_store(request: Request) -> UsageStore:
    return request.app.state.usage_store
