from mongoengine import DoesNotExist
import logging
from server.app.shared.models.product_category_model import ProductCategory

_logger = logging.getLogger(__name__)

class ProductCategoryDao:

    def __init__(self):
        self.product_category_model = ProductCategory()

    def get_category_by_id(self, category_id: str):
        try:
            plan = self.product_category_model.objects.get(id=category_id).first()
            _logger.info(f"get_by_id: Plan fetched: {plan.to_dict()}")
            return plan
        except DoesNotExist:
            _logger.error(f"Category with ID {category_id} does not exist.")
            return None
        except Exception as e:
            _logger.error(f"Error fetching Category by ID {category_id}: {str(e)}")
            return None

