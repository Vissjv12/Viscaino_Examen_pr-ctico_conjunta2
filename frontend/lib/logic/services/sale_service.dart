import '../../data/models/sale.dart';
import '../../data/models/sale_item.dart';
import '../../data/network/api_client.dart';
import '../../data/repositories/api_sale_repository.dart';
import '../../data/repositories/product_repository.dart';
import '../../data/repositories/sale_repository.dart';
import '../observers/stock_change_notifier.dart';
import '../results/operation_result.dart';
import '../validators/sale_validator.dart';

/// Servicio de ventas en el cliente Flutter.
/// Delega el descuento de stock y registro de venta a la transacción ACID del backend
/// y conserva el patrón Observer (`StockChangeNotifier`) para actualizar las pantallas.
class SaleService {
  SaleService({
    required SaleRepository saleRepository,
    required ProductRepository productRepository,
    StockChangeNotifier? stockChangeNotifier,
  })  : _saleRepository = saleRepository,
        _productRepository = productRepository,
        _stockChangeNotifier =
            stockChangeNotifier ?? StockChangeNotifier.instance;

  final SaleRepository _saleRepository;
  final ProductRepository _productRepository;
  final StockChangeNotifier _stockChangeNotifier;

  Future<OperationResult<Sale>> createSale({
    required List<SaleItem> items,
    required PaymentMethod paymentMethod,
    String observations = '',
    String customerName = '',
    String customerEmail = '',
  }) async {
    final itemErrors = SaleValidator.validateSaleItems(items);
    if (itemErrors.isNotEmpty) {
      return OperationResult<Sale>.failure(message: itemErrors.join('\n'));
    }

    final stockErrors = SaleValidator.validateStockForAllItems(items);
    if (stockErrors.isNotEmpty) {
      return OperationResult<Sale>.failure(message: stockErrors.join('\n'));
    }

    final customerErrors = SaleValidator.validateCustomerInfo(
      customerName.isEmpty ? null : customerName,
      customerEmail.isEmpty ? null : customerEmail,
    );
    if (customerErrors.isNotEmpty) {
      return OperationResult<Sale>.failure(message: customerErrors.join('\n'));
    }

    try {
      final apiRepo = _saleRepository as ApiSaleRepository;
      final sale = await apiRepo.createAtomicSale(
        items: items,
        paymentMethod: paymentMethod,
        observations: observations.trim(),
        customerName: customerName.trim(),
        customerEmail: customerEmail.trim(),
      );

      // Notificar a los observadores (InventoryPage y SalesPage) los nuevos stocks
      for (final item in sale.items) {
        final newStock = item.product.stock;
        final oldStock = newStock + item.quantity;
        _stockChangeNotifier.notifyStockChanged(
          item.product,
          oldStock,
          newStock,
        );
        if (newStock == 0) {
          _stockChangeNotifier.notifyStockUnavailable(item.product);
        }
      }

      return OperationResult<Sale>.success(
        message: 'Nota de venta ${sale.saleNumber} creada con ACID.',
        data: sale,
      );
    } on ApiException catch (e) {
      return OperationResult<Sale>.failure(message: e.message);
    } catch (error) {
      return OperationResult<Sale>.failure(
        message: 'No se pudo crear la nota de venta: $error',
      );
    }
  }

  Future<OperationResult<Sale>> completeSale(String saleId) async {
    final sale = await _saleRepository.findById(saleId);
    if (sale == null) {
      return OperationResult<Sale>.failure(message: 'No se encontró la venta.');
    }
    return OperationResult<Sale>.success(
      message: 'La venta ya está completada.',
      data: sale,
    );
  }

  Future<OperationResult<void>> cancelSale(String saleId) async {
    try {
      final sale = await _saleRepository.findById(saleId);
      if (sale == null) {
        return OperationResult<void>.failure(
          message: 'No se encontró la venta.',
        );
      }

      // El backend cancela y restaura el stock en una sola transacción ACID
      await _saleRepository.cancel(saleId);

      for (final item in sale.items) {
        final updated = await _productRepository.findById(item.product.id);
        if (updated != null) {
          _stockChangeNotifier.notifyStockChanged(
            updated,
            updated.stock - item.quantity,
            updated.stock,
          );
        }
      }

      return OperationResult<void>.success(
        message: 'Venta cancelada y stock restaurado correctamente.',
      );
    } on ApiException catch (e) {
      return OperationResult<void>.failure(message: e.message);
    } catch (error) {
      return OperationResult<void>.failure(
        message: 'No se pudo cancelar la venta: $error',
      );
    }
  }

  Future<OperationResult<List<Sale>>> getSales({
    bool includeCancelled = false,
  }) async {
    try {
      final sales = await _saleRepository.findAll(
        includeCompleted: true,
        includeCancelled: includeCancelled,
      );

      return OperationResult<List<Sale>>.success(
        message: sales.isEmpty
            ? 'No hay ventas registradas.'
            : 'Ventas consultadas correctamente.',
        data: sales,
      );
    } on ApiException catch (e) {
      return OperationResult<List<Sale>>.failure(message: e.message);
    } catch (error) {
      return OperationResult<List<Sale>>.failure(
        message: 'No se pudo consultar las ventas: $error',
      );
    }
  }

  Future<OperationResult<Sale>> getSaleById(String saleId) async {
    try {
      final sale = await _saleRepository.findById(saleId);
      if (sale == null) {
        return OperationResult<Sale>.failure(
          message: 'No se encontró la venta.',
        );
      }
      return OperationResult<Sale>.success(
        message: 'Venta consultada correctamente.',
        data: sale,
      );
    } on ApiException catch (e) {
      return OperationResult<Sale>.failure(message: e.message);
    } catch (error) {
      return OperationResult<Sale>.failure(
        message: 'No se pudo consultar la venta: $error',
      );
    }
  }

  Future<OperationResult<List<Sale>>> searchSales({
    String query = '',
    SaleStatus? status,
  }) async {
    try {
      final sales = await _saleRepository.findAll(
        includeCompleted: true,
        includeCancelled: true,
      );

      final normalizedQuery = query.trim().toLowerCase();
      final filteredSales = sales.where((sale) {
        final matchesQuery = normalizedQuery.isEmpty ||
            sale.saleNumber.toLowerCase().contains(normalizedQuery) ||
            sale.customerName.toLowerCase().contains(normalizedQuery) ||
            sale.customerEmail.toLowerCase().contains(normalizedQuery);

        final matchesStatus = status == null || sale.status == status;
        return matchesQuery && matchesStatus;
      }).toList();

      return OperationResult<List<Sale>>.success(
        message: filteredSales.isEmpty
            ? 'No se encontraron ventas.'
            : 'Ventas consultadas correctamente.',
        data: filteredSales,
      );
    } catch (error) {
      return OperationResult<List<Sale>>.failure(
        message: 'No se pudo realizar la búsqueda: $error',
      );
    }
  }
}
