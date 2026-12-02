from dishka import Provider, Scope

from modules.offers.offer_service import OfferService

provider = Provider(scope=Scope.APP)
provider.provide(OfferService)
