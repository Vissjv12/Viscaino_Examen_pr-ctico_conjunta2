import '../models/product.dart';
import '../network/api_client.dart';
import 'product_repository.dart';

/// [SOLID - L / D] Implementación HTTP de ProductRepository conectada a FastAPI.
/// Sustituye a InMemoryProductRepository sin modificar las pantallas ni el servicio.
class ApiProductRepository implements ProductRepository {
  ApiProductRepository({required ApiClient apiClient}) : _apiClient = apiClient;

  final ApiClient _apiClient;

  @override
  Future<List<Product>> findAll({bool includeInactive = false}) async {
    final data = await _apiClient.get(
      '/api/products',
      queryParameters: {'include_inactive': includeInactive.toString()},
    ) as List<dynamic>;

    return data
        .map((item) => Product.fromMap(Map<String, dynamic>.from(item as Map)))
        .toList();
  }

  @override
  Future<Product?> findById(String id) async {
    try {
      final data = await _apiClient.get('/api/products/$id');
      return Product.fromMap(Map<String, dynamic>.from(data as Map));
    } on ApiException catch (e) {
      if (e.statusCode == 404) return null;
      rethrow;
    }
  }

  @override
  Future<Product?> findBySku(String sku) async {
    final all = await findAll(includeInactive: true);
    final target = sku.trim().toUpperCase();
    for (final product in all) {
      if (product.sku.trim().toUpperCase() == target) {
        return product;
      }
    }
    return null;
  }

  @override
  Future<void> save(Product product) async {
    await _apiClient.post(
      '/api/products',
      body: {
        'sku': product.sku,
        'name': product.name,
        'price': product.price,
        'stock': product.stock,
        'category': product.category,
        'location': product.location,
      },
    );
  }

  @override
  Future<void> update(Product product) async {
    await _apiClient.put(
      '/api/products/${product.id}',
      body: {
        'sku': product.sku,
        'name': product.name,
        'price': product.price,
        'stock': product.stock,
        'category': product.category,
        'location': product.location,
        'status': product.status.name,
      },
    );
  }

  @override
  Future<void> deactivate(String id) async {
    await _apiClient.delete('/api/products/$id');
  }

  @override
  Future<bool> existsBySku(
    String sku, {
    String? excludingProductId,
  }) async {
    final all = await findAll(includeInactive: true);
    final target = sku.trim().toUpperCase();
    return all.any(
      (p) =>
          p.sku.trim().toUpperCase() == target &&
          (excludingProductId == null || p.id != excludingProductId),
    );
  }
}
