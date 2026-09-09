from datetime import datetime
from pydantic import BaseModel

class AuditLogData(BaseModel):
    id:int; admin_user_id:int|None; action:str
    resource_type:str|None; resource_id:str|None
    description:str|None; created_at:datetime