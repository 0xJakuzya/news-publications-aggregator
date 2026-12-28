from abc import ABC, abstractmethod

class BaseScraper(ABC):
    @abstractmethod
    async def connect(self):
        pass

    @abstractmethod
    async def parse(self, source, **kwargs):
        pass

    @abstractmethod
    async def disconnect(self):
        pass