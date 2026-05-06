from typing import Annotated

from pydantic import BaseModel, StringConstraints


TextInput = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=10000,
        strict=True,
    ),
]


class ExtractPersonDescriptionRequest(BaseModel):
    text: TextInput
