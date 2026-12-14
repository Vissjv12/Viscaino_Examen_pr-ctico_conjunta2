import '../models/stock_alert.dart';
import '../network/api_client.dart';
import 'stock_alert_repository.dart';

/// [SOLID - L / D] Implementación HTTP de StockAlertRepository conectada a FastAPI.
class ApiStockAlertRepository implements StockAlertRepository {
  ApiStockAlertRepository({required ApiClient apiClient})
      : _apiClient = apiClient;

  final ApiClient _apiClient;

  StockAlert _parseAlert(Map<String, dynamic> map) {
    return StockAlert(
      id: map['id'].toString(),
      productId: map['product_id'].toString(),
      minimumQuantity: int.parse(map['minimum_quantity'].toString()),
      isActive: map['is_active'] as bool? ?? true,
    );
  }

  @override
  Future<List<StockAlert>> findAll() async {
    final data = await _apiClient.get('/api/stock-alerts') as List<dynamic>;
    return data
        .map((e) => _parseAlert(Map<String, dynamic>.from(e as Map)))
        .toList();
  }

  @override
  Future<StockAlert?> findById(String id) async {
    final all = await findAll();
    for (final a in all) {
      if (a.id == id) return a;
    }
    return null;
  }

  @override
  Future<StockAlert?> findByProductId(String productId) async {
    final all = await findAll();
    for (final a in all) {
      if (a.productId == productId) return a;
    }
    return null;
  }

  @override
  Future<void> save(StockAlert alert) async {
    await _apiClient.post(
      '/api/stock-alerts',
      body: {
        'product_id': alert.productId,
        'minimum_quantity': alert.minimumQuantity,
        'is_active': alert.isActive,
      },
    );
  }

  @override
  Future<void> update(StockAlert alert) async {
    await save(alert);
  }

  @override
  Future<void> delete(String id) async {
    await _apiClient.delete('/api/stock-alerts/$id');
  }
}
