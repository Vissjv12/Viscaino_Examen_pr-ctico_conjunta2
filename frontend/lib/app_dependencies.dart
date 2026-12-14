import 'data/network/api_client.dart';
import 'data/repositories/api_product_repository.dart';
import 'data/repositories/api_sale_repository.dart';
import 'data/repositories/api_stock_alert_repository.dart';
import 'logic/controllers/auth_controller.dart';
import 'logic/controllers/product_controller.dart';
import 'logic/controllers/sale_controller.dart';
import 'logic/controllers/stock_alert_controller.dart';
import 'logic/observers/stock_change_notifier.dart';
import 'logic/services/auth_service.dart';
import 'logic/services/product_service.dart';
import 'logic/services/sale_service.dart';
import 'logic/services/stock_alert_service.dart';

/// Raíz de composición del cliente Flutter.
/// [SOLID - D] Inyecta las implementaciones HTTP (`Api*Repository`) conectadas
/// al backend FastAPI sin alterar las pantallas ni controladores.
class AppDependencies {
  AppDependencies() {
    final apiClient = ApiClient();
    final productRepository = ApiProductRepository(apiClient: apiClient);
    final saleRepository = ApiSaleRepository(apiClient: apiClient);
    final stockAlertRepository = ApiStockAlertRepository(apiClient: apiClient);
    final stockChangeNotifier = StockChangeNotifier.instance;

    final authService = AuthService(apiClient: apiClient);

    final productService = ProductService(
      productRepository: productRepository,
    );

    final saleService = SaleService(
      saleRepository: saleRepository,
      productRepository: productRepository,
      stockChangeNotifier: stockChangeNotifier,
    );

    final stockAlertService = StockAlertService(
      stockAlertRepository: stockAlertRepository,
      productRepository: productRepository,
    );

    authController = AuthController(authService: authService);
    productController = ProductController(productService: productService);
    saleController = SaleController(saleService: saleService);
    stockAlertController = StockAlertController(
      stockAlertService: stockAlertService,
    );
  }

  late final AuthController authController;
  late final ProductController productController;
  late final SaleController saleController;
  late final StockAlertController stockAlertController;
}
