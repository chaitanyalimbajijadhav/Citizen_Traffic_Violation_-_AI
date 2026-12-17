class UserModel {
  final int id;
  final String name;
  final String? email;
  final String? phoneNumber;
  final String role;
  final bool isActive;

  const UserModel({
    required this.id,
    required this.name,
    this.email,
    this.phoneNumber,
    required this.role,
    required this.isActive,
  });

  factory UserModel.fromMap(Map<String, dynamic> map) {
    return UserModel(
      id: (map['id'] as num).toInt(),
      name: map['full_name']?.toString() ?? map['name']?.toString() ?? '',
      email: map['email']?.toString(),
      phoneNumber: map['phone_number']?.toString(),
      role: map['role']?.toString() ?? 'CITIZEN',
      isActive: map['is_active'] as bool? ?? true,
    );
  }
}
