from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, SecretStr

DatabaseType = Literal["sqlite", "postgresql", "mysql", "mssql"]


class ConnectionSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=100)
    db_type: DatabaseType
    host: str = Field("", max_length=255)
    port: int | None = Field(None, ge=1, le=65535)
    database: str = Field("", max_length=512)
    username: str = Field("", max_length=255)
    password: SecretStr = Field(default=SecretStr(""), max_length=2048)
    connection_string: SecretStr = Field(default=SecretStr(""), max_length=4096)
    ssl_mode: Literal["verify-full", "require", "disable"] = "verify-full"
    allowed_schemas: list[str] = Field(default_factory=list, max_length=500)
    allowed_tables: list[str] = Field(default_factory=list, max_length=500)
    masked_columns: list[str] = Field(default_factory=list, max_length=500)
    sap_business_one: bool = False
    business_terms: dict[str, Annotated[list[Annotated[str, Field(max_length=120)]], Field(max_length=15)]] = Field(
        default_factory=dict, max_length=500,
    )


class ConnectionInfo(BaseModel):
    id: str
    name: str
    db_type: DatabaseType
    host: str
    port: int | None
    database: str
    ssl_mode: str
    allowed_schemas: list[str]
    allowed_tables: list[str]
    masked_columns: list[str]
    sap_business_one: bool


class ConnectionTest(BaseModel):
    connected: bool
    dialect: str
