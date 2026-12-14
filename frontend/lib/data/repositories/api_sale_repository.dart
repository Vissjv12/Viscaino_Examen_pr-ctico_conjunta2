import '../models/product.dart';
import '../models/sale.dart';
import '../models/sale_item.dart';
import '../network/api_client.dart';
import 'sale_repository.dart';

/// [SOLID - L / D] Implementación HTTP de SaleRepository conectada al backend ACID.
class ApiSaleRepository implements SaleRepository {
  ApiSaleRepository({required ApiClient apiClient}) : _apiClient = apiClient;

  final ApiClient _apiClient;

  Sale _parseSale(Map<String, dynamic> map) {
    final rawItems = (map['items'] as List<dynamic>? ?? []);
    final items = rawItems.map((raw) {
      final itemMap = Map<String, dynamic>.from(raw as Map);
      return SaleItem(
        id: itemMap['id'].toString(),
        product: Product.fromMap(
          Map<String, dynamic>.from(itemMap['product'] as Map),
        ),
        quantity: int.parse(itemMap['quantity'].toString()),
        unitPrice: double.parse(itemMap['unit_price'].toString()),
      );
    }).toList();

    return Sale(
      id: map['id'].toString(),
      saleNumber: map['sale_number'].toString(),
      items: items,
      subtotal: double.parse(map['subtotal'].toString()),
      taxAmount: double.parse(map['tax_amount'].toString()),
      total: double.parse(map['total'].toString()),
      paymentMethod: PaymentMethod.values.firstWhere(
        (m) => m.name == map['payment_method'],
        orElse: () => PaymentMethod.other,
      ),
      status: SaleStatus.values.firstWhere(
        (s) => s.name == map['status'],
        orElse: () => SaleStatus.completed,
      ),
      createdAt: DateTime.parse(map['created_at'].toString()),
      observations: map['observations']?.toString() ?? '',
      customerName: map['customer_name']?.toString() ?? '',
      customerEmail: map['customer_email']?.toString() ?? '',
    );
  }

  /// Crea una venta atómica en PostgreSQL (ACID) y retorna la venta confirmada.
  Future<Sale> createAtomicSale({
    required List<SaleItem> items,
    required PaymentMethod paymentMethod,
    String observations = '',
    String customerName = '',
    String customerEmail = '',
    String pricingStrategy = 'standard',
  }) async {
    final data = await _apiClient.post(
      '/api/sales',
      body: {
        'items': items
            .map((i) => {'product_id': i.product.id, 'quantity': i.quantity})
            .toList(),
        'payment_method': paymentMethod.name,
        'observations': observations,
        'customer_name': customerName,
        'customer_email': customerEmail,
        'pricing_strategy': pricingStrategy,
      },
    );
    return _parseSale(Map<String, dynamic>.from(data as Map));
  }

  @override
  Future<List<Sale>> findAll({
    bool includeCompleted = false,
    bool includeCancelled = false,
  }) async {
    final data = await _apiClient.get(
      '/api/sales',
      queryParameters: {'include_cancelled': includeCancelled.toString()},
    ) as List<dynamic>;

    final sales = data
        .map((e) => _parseSale(Map<String, dynamic>.from(e as Map)))
        .toList();

    return sales.where((sale) {
      if (sale.isCompleted && !includeCompleted) return false;
      if (sale.isCancelled && !includeCancelled) return false;
      return true;
    }).toList();
  }

  @override
  Future<Sale?> findById(String id) async {
    try {
      final data = await _apiClient.get('/api/sales/$id');
      return _parseSale(Map<String, dynamic>.from(data as Map));
    } on ApiException catch (e) {
      if (e.statusCode == 404) return null;
      rethrow;
    }
  }

  @override
  Future<Sale?> findBySaleNumber(String saleNumber) async {
    final all = await findAll(includeCompleted: true, includeCancelled: true);
    for (final s in all) {
      if (s.saleNumber == saleNumber) return s;
    }
    return null;
  }

  @override
  Future<void> save(Sale sale) async {
    await createAtomicSale(
      items: sale.items,
      paymentMethod: sale.paymentMethod,
      observations: sale.observations,
      customerName: sale.customerName,
      customerEmail: sale.customerEmail,
    );
  }

  @override
  Future<void> update(Sale sale) async {
    // Las ventas confirmadas en PostgreSQL son inmutables (solo se cancelan atómicamente).
  }

  @override
  Future<void> cancel(String id) async {
    await _apiClient.post('/api/sales/$id/cancel');
  }

  @override
  Future<int> getNextSaleNumber() async {
    final all = await findAll(includeCompleted: true, includeCancelled: true);
    return all.length + 1;
  }
}
