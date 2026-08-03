class TemplateAlreadyExistsError(Exception):
    def __init__(self, code: str):
        self.code = code

        super().__init__(
            f"Template with code '{code}' already exists."
        )


class TemplateNotFoundError(Exception):
    def __init__(self, value: str | int):
        super().__init__(
            f"Template '{value}' not found."
        )

class TemplateVersionNotFoundError(Exception):
    def __init__(self, version_id: int):
        super().__init__(
            f"Template version with id '{version_id}' not found."
        )