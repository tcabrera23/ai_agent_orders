import unittest
from app import validate_order_against_menu, ClientOrder, OrderItem, consult_menu, save_order_to_file
import pandas as pd
from unittest.mock import patch, MagicMock
import json
import os

class TestOrderAgent(unittest.TestCase):
    
    def setUp(self):
        # Mock Menu Data
        self.mock_menu_data = {
            'nombre': ['Café Latte', 'Medialuna', 'Tostado'],
            'categoria': ['Bebidas', 'Comida', 'Comida'],
            'descripcion': ['Café con leche', 'De manteca', 'Jamón y queso'],
            'precio_base': [4500, 800, 3500],
            'tamaños': [None, None, None],
            'variedades': [None, None, None],
            'opciones': [None, None, None]
        }
        self.df_menu = pd.DataFrame(self.mock_menu_data)

    def test_validate_order_valid_item(self):
        """Test validation with valid dictionary items converted to OrderItem objects"""
        # Mocking the global df_menu in app (implicitly via the function use if we could patch it, 
        # but since app.py loads it globally, we might need to patch 'app.df_menu')
        
        with patch('app.df_menu', self.df_menu):
            # Create valid order items
            item = OrderItem(
                nombre="Café Latte",
                cantidad=1,
                precio_unitario=4500,
                subtotal=4500
            )
            order = ClientOrder(
                nombre_cliente="Test User",
                items=[item],
                total=4500
            )
            
            is_valid, message = validate_order_against_menu(order)
            self.assertTrue(is_valid)
            self.assertEqual(message, "Pedido válido")

    def test_validate_order_invalid_item(self):
        """Test validation with an item not in menu"""
        with patch('app.df_menu', self.df_menu):
            item = OrderItem(
                nombre="Pizza",
                cantidad=1,
                precio_unitario=10000,
                subtotal=10000
            )
            order = ClientOrder(
                nombre_cliente="Test User",
                items=[item],
                total=10000
            )
            
            is_valid, message = validate_order_against_menu(order)
            self.assertFalse(is_valid)
            self.assertIn("no se encuentra en el menú", message)

    def test_consult_menu_tool(self):
        """Test the pandas search tool"""
        with patch('app.df_menu', self.df_menu):
            result = consult_menu.invoke("latte")
            self.assertIn("Café Latte", result)
            self.assertIn("$4500", result)
            
            result_empty = consult_menu.invoke("cerveza")
            self.assertIn("No se encontraron productos", result_empty)

    def test_save_order(self):
        """Test saving order to file"""
        item = OrderItem(
            nombre="Café Latte",
            cantidad=1,
            precio_unitario=4500,
            subtotal=4500
        )
        order = ClientOrder(
            nombre_cliente="Test User",
            items=[item],
            total=4500
        )
        
        # Patch open to avoid writing to real file during test
        with patch('builtins.open', unittest.mock.mock_open(read_data='[]')) as mock_file:
            with patch('json.dump') as mock_json_dump:
                order_id = save_order_to_file(order)
                self.assertTrue(len(order_id) > 0)
                mock_json_dump.assert_called_once()

if __name__ == '__main__':
    unittest.main()
