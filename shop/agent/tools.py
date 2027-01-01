"""Agent tools. They receive their dependencies, so tests can pass fakes."""

import base64
import json
from pathlib import Path
from typing import Optional

from langchain.tools import tool
from langchain_core.messages import HumanMessage

from shop.services import Catalog

IMAGE_TYPES = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}

VISION_PROMPT = (
    "Look at this product image and extract its key attributes. "
    "Return ONLY a JSON object with these fields:\n"
    "- product_type: what kind of product it is (e.g. honey, olive oil, almonds)\n"
    "- search_query: a short keyword to search for it (e.g. 'honey', 'olive oil')\n"
    "- is_organic: true if the label says organic, false if not, null if unclear\n"
    "- description: one sentence describing the product"
)


def build_tools(catalog: Catalog, vision_llm, upload_dir: str) -> list:
    allowed_dir = Path(upload_dir).resolve()

    @tool
    def search_products(query: str, max_price: Optional[float] = None, is_organic: Optional[bool] = None) -> str:
        """
        Search the product database by keyword (matched against name, description, and category).
        Optionally filter by maximum price and/or organic status.
        Returns a JSON array of matching products, each with: id, name, category, price,
        description, is_organic.
        """
        return json.dumps(catalog.search_products(query, max_price, is_organic))

    @tool
    def get_ratings(product_ids: list[int]) -> str:
        """
        Get the average customer rating and review count for several products at once.
        Pass every candidate product ID in one call.
        Returns a JSON array of objects with: product_id, average_rating, review_count.
        """
        return json.dumps(catalog.get_ratings(product_ids))

    @tool
    def checkout(product_id: int) -> str:
        """
        Place an order for the given product ID. Saves the order to the database and returns
        a confirmation message with the order ID, product name, and price.
        """
        order = catalog.place_order(product_id)
        if order is None:
            return f"Error: product with ID {product_id} not found."
        return (
            f"Order #{order['order_id']} confirmed! '{order['name']}' has been successfully ordered "
            f"for ${order['price']:.2f}. Your order will arrive in 3-5 business days. "
            f"Thank you for shopping with us!"
        )

    @tool
    def describe_product_image(image_path: str) -> str:
        """
        Analyze a product image and return its key attributes as a JSON object.
        Use this when the user uploads a photo of a product they are interested in.
        The returned attributes can be used directly with search_products.
        """
        # The path comes from the model, so only read images inside the upload folder.
        path = Path(image_path).resolve()
        mime = IMAGE_TYPES.get(path.suffix.lower())
        if mime is None or not path.is_relative_to(allowed_dir) or not path.is_file():
            return "Error: that is not an uploaded image."

        data = base64.b64encode(path.read_bytes()).decode()
        message = HumanMessage(content=[
            {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{data}"}},
            {"type": "text", "text": VISION_PROMPT},
        ])
        return vision_llm.invoke([message]).content

    return [search_products, get_ratings, checkout, describe_product_image]
